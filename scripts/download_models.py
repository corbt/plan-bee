#!/usr/bin/env python3
"""Download open-weight GGUF models for Plan Bee's offline AI assistant into models/.

Presets (matching harness/models.conf):
  light  (~6.0 GB)   Qwen3.5-9B UD-Q4_K_XL       — runs on 16 GB RAM laptops
  main   (~33.1 GB)  Qwen4-35B-A3B UD-IQ4_NL     — best accuracy, 32 GB+ RAM (2 split shards)
  all    (~39.1 GB)  Both main and light (recommended for shared drives)
  gemma  (~17.0 GB)  Optional Gemma 4 26B-A4B IT UD-Q4_K_XL (second-opinion model)
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

MODELS = {
    "main": [
        (
            "Qwen4-35B-A3B-UD-IQ4_NL-00001-of-00002.gguf",
            "https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/resolve/main/UD-IQ4_NL/Qwen4-35B-A3B-UD-IQ4_NL-00001-of-00002.gguf",
            "0a424f33976fab7bd827b2234482eb53e1b330bda3fc8a9c2d0fdb0c8c67c71b",
            "21.6 GB",
        ),
        (
            "Qwen4-35B-A3B-UD-IQ4_NL-00002-of-00002.gguf",
            "https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/resolve/main/UD-IQ4_NL/Qwen4-35B-A3B-UD-IQ4_NL-00002-of-00002.gguf",
            "419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4",
            "11.5 GB",
        ),
    ],
    "light": [
        (
            "Qwen3.5-9B-UD-Q4_K_XL.gguf",
            "https://huggingface.co/unsloth/Qwen3.5-9B-GGUF/resolve/main/Qwen3.5-9B-UD-Q4_K_XL.gguf",
            "6f5d30666c2d8ae16a306e616d95341dcf3cc46810df84d7e6f5a7d1e4c1b293",
            "6.0 GB",
        ),
    ],
    "gemma": [
        (
            "gemma-4-26B-A4B-it-UD-Q4_K_XL.gguf",
            "https://huggingface.co/unsloth/gemma-4-26B-A4B-it-GGUF/resolve/main/gemma-4-26B-A4B-it-UD-Q4_K_XL.gguf",
            "ef728c8e0c337fd1067b947af006e38a9ef2419e56feced4fd29b4bf0636e30c",
            "17.0 GB",
        ),
    ],
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1 << 22):
            h.update(chunk)
    return h.hexdigest()


def download_file(url: str, dest: Path, expected_sha: str, verify: bool) -> None:
    if dest.is_file():
        if not verify:
            print(f"  [skip] {dest.name} (already exists)")
            return
        print(f"  [check] verifying {dest.name}…", flush=True)
        if sha256_file(dest) == expected_sha:
            print(f"  [ok]    {dest.name} matches SHA-256")
            return
        print(f"  [retry] {dest.name} checksum mismatch; re-downloading")

    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    curl = shutil.which("curl")
    if curl:
        print(f"  [get]   {dest.name} via curl (resumable)…", flush=True)
        subprocess.run([curl, "-L", "-C", "-", "--fail", "-o", str(part), url], check=True)
    else:
        print(f"  [get]   {dest.name} via Python…", flush=True)
        req = urllib.request.Request(url, headers={"User-Agent": "plan-bee-downloader"})
        with urllib.request.urlopen(req, timeout=120) as r, part.open("wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
    if verify:
        print(f"  [check] verifying SHA-256 of {dest.name}…", flush=True)
        got = sha256_file(part)
        if got != expected_sha:
            raise ValueError(f"SHA-256 mismatch for {dest.name}: got {got}, expected {expected_sha}")
    part.rename(dest)
    print(f"  [done]  {dest.name}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", choices=["light", "main", "all", "gemma"], default="all")
    ap.add_argument("--dest", type=Path, default=ROOT / "models", help="Models output directory")
    ap.add_argument("--no-verify", action="store_true", help="Skip SHA-256 verification")
    ap.add_argument("--dry-run", action="store_true", help="Show files and URLs without downloading")
    args = ap.parse_args()

    keys = ["main", "light"] if args.model == "all" else [args.model]
    files = [item for k in keys for item in MODELS[k]]
    if args.dry_run:
        for fname, url, sha, size in files:
            print(f"{fname} ({size})\n  {url}\n  sha256: {sha}")
        return

    for fname, url, sha, _ in files:
        download_file(url, args.dest / fname, sha, not args.no_verify)


if __name__ == "__main__":
    main()
