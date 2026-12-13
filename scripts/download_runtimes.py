#!/usr/bin/env python3
"""Build kitmap and download offline runtimes (llama.cpp, kiwix-tools, map fonts, PDF.js).

Plan Bee can use either bundled portable runtimes inside apps/ (ideal for an external USB drive)
or system-installed binaries on PATH (e.g. Homebrew `llama.cpp` and `kiwix-tools`).
"""

from __future__ import annotations

import argparse
import hashlib
import io
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

LLAMA_TAG = "b12973"
LLAMA_ASSETS = {
    "macos-arm64": (
        f"https://github.com/ggml-org/llama.cpp/releases/download/{LLAMA_TAG}/llama-{LLAMA_TAG}-bin-macos-arm64.tar.gz",
        "532a020383a8f6a6431a5ea84bf8c65e5cfa8e6be6a89d1f6ef40d5a283b366e",
    ),
    "macos-x64": (
        f"https://github.com/ggml-org/llama.cpp/releases/download/{LLAMA_TAG}/llama-{LLAMA_TAG}-bin-macos-x64.tar.gz",
        "2a80b40f2e5aab0fea20d3bd06e9ab3cae88188d15dcc2d5957609b08b2365b3",
    ),
    "linux-x64": (
        f"https://github.com/ggml-org/llama.cpp/releases/download/{LLAMA_TAG}/llama-{LLAMA_TAG}-bin-ubuntu-x64.tar.gz",
        "ab43171d0d7abe93d89c5eb87f4e0979ed1f576a151e60ffda3562d6fd347b04",
    ),
    "windows-x64": (
        f"https://github.com/ggml-org/llama.cpp/releases/download/{LLAMA_TAG}/llama-{LLAMA_TAG}-bin-win-vulkan-x64.zip",
        "773341304d3cec928b746586ecc2d7d08a8a03e12dbaef13bc01b5353b1de87e",
    ),
    "windows-cpu": (
        f"https://github.com/ggml-org/llama.cpp/releases/download/{LLAMA_TAG}/llama-{LLAMA_TAG}-bin-win-cpu-x64.zip",
        "617e10f8d9ad0029660fa2507c330e2141f98fb29c8712af6f4e4af7a2b3785f",
    ),
}

KIWIX_ASSETS = {
    "macos-arm64": (
        "https://download.kiwix.org/release/kiwix-tools/kiwix-tools_macos-arm64-3.8.2.tar.gz",
        "5c64d43176627e558a117146b02ea36b7da2b0cd3a332cbff075cde05d9585f9",
    ),
    "macos-x64": (
        "https://download.kiwix.org/release/kiwix-tools/kiwix-tools_macos-x86_64-3.8.2.tar.gz",
        "ae341280e97ad5902e7a4282a24340eac7d7061c267661c0ef2a88a34547f247",
    ),
    "linux-x64": (
        "https://download.kiwix.org/release/kiwix-tools/kiwix-tools_linux-x86_64-3.8.2.tar.gz",
        "b0ae98dd344aa0469a15ab42feff6d5aafb79541a82fb4e2647c74b073123815",
    ),
    "linux-arm64": (
        "https://download.kiwix.org/release/kiwix-tools/kiwix-tools_linux-aarch64-3.8.2.tar.gz",
        "a9898fc5363437327350db669bbc03dcc7ecfd498dae727d7184bebe77019514",
    ),
    "windows-x64": (
        "https://download.kiwix.org/release/kiwix-tools/kiwix-tools_win-x86_64-3.8.1.zip",
        "fcd01ed2b93e9a68632c7863c83b9f66bf64406a66357be1df7b8b75596f3e45",
    ),
}

PROTOMAPS_FONTS_ZIP = "https://github.com/protomaps/basemaps-assets/archive/refs/heads/main.zip"


def detect_platform() -> str:
    m = platform.machine().lower()
    arch = "arm64" if m in ("arm64", "aarch64") else "x64"
    if sys.platform == "darwin":
        return f"macos-{arch}"
    if os.name == "nt":
        return "windows-x64"
    return f"linux-{arch}"


def fetch_bytes(url: str, expected_sha: str | None = None) -> bytes:
    print(f"  [get] {url}", flush=True)
    req = urllib.request.Request(url, headers={"User-Agent": "plan-bee-setup"})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = r.read()
    if expected_sha:
        got = hashlib.sha256(data).hexdigest()
        if got != expected_sha:
            raise ValueError(f"SHA-256 mismatch for {url}: got {got}, expected {expected_sha}")
    return data


def extract_archive(data: bytes, url: str, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    if url.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            zf.extractall(dest)
    else:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tf:
            tf.extractall(dest)


def build_kitmap(plat: str, dest_root: Path) -> None:
    go = shutil.which("go")
    if not go:
        print("  [skip] kitmap: `go` not found on PATH (install Go 1.22+ to build apps/maps/src)")
        return
    goos, goarch = {
        "macos-arm64": ("darwin", "arm64"),
        "macos-x64": ("darwin", "amd64"),
        "linux-x64": ("linux", "amd64"),
        "linux-arm64": ("linux", "arm64"),
        "windows-x64": ("windows", "amd64"),
    }[plat]
    ext = ".exe" if goos == "windows" else ""
    out = dest_root / "apps/maps" / f"kitmap-{goos}-{goarch}{ext}"
    out.parent.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, GOOS=goos, GOARCH=goarch, CGO_ENABLED="0")
    print(f"  [build] {out.relative_to(dest_root)}", flush=True)
    subprocess.run([go, "build", "-o", str(out), "."], cwd=ROOT / "apps/maps/src", env=env, check=True)


def install_llama(plat: str, dest_root: Path) -> None:
    targets = [(plat, dest_root / "apps/llm/llama.cpp" / plat)]
    if plat == "windows-x64":
        targets.append(("windows-cpu", dest_root / "apps/llm/llama.cpp/portable-cpu"))
    for key, out_dir in targets:
        if key not in LLAMA_ASSETS:
            print(f"  [skip] no prebuilt llama.cpp archive configured for {key}; install llama-server on PATH")
            continue
        url, sha = LLAMA_ASSETS[key]
        data = fetch_bytes(url, sha)
        extract_archive(data, url, out_dir)
        print(f"  [ok] llama.cpp -> {out_dir}")


def install_kiwix(plat: str, dest_root: Path) -> None:
    if plat not in KIWIX_ASSETS:
        print(f"  [skip] no prebuilt kiwix-tools archive for {plat}; install kiwix-serve on PATH")
        return
    url, sha = KIWIX_ASSETS[plat]
    folder = "windows-x86_64" if plat == "windows-x64" else plat.replace("x64", "x86_64").replace("linux-arm64", "linux-aarch64")
    out_dir = dest_root / "apps/kiwix" / folder
    data = fetch_bytes(url, sha)
    tmp = out_dir.parent / ".kiwix-tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    extract_archive(data, url, tmp)
    # Flatten single nested directory from kiwix-tools tarball
    children = [p for p in tmp.iterdir() if p.is_dir()]
    src = children[0] if len(children) == 1 else tmp
    out_dir.mkdir(parents=True, exist_ok=True)
    for item in src.iterdir():
        target = out_dir / item.name
        if target.exists():
            if target.is_dir():
                shutil.rmtree(target)
            else:
                target.unlink()
        shutil.move(str(item), str(target))
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"  [ok] kiwix-tools -> {out_dir}")


def install_map_fonts(dest_root: Path) -> None:
    fonts_dir = dest_root / "maps/viewer/fonts"
    if (fonts_dir / "Noto Sans Regular").is_dir():
        print(f"  [skip] map fonts already present in {fonts_dir}")
        return
    data = fetch_bytes(PROTOMAPS_FONTS_ZIP)
    fonts_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        for m in zf.infolist():
            if m.is_dir():
                continue
            parts = Path(m.filename).parts
            if len(parts) >= 3 and parts[1] == "fonts":
                rel = Path(*parts[2:])
                out = fonts_dir / rel
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(zf.read(m))
    print(f"  [ok] MapLibre Noto Sans fonts -> {fonts_dir}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--platform", default=detect_platform(), choices=["macos-arm64", "macos-x64", "linux-x64", "linux-arm64", "windows-x64", "all"])
    ap.add_argument("--dest", type=Path, default=ROOT, help="Kit root directory (default: repo root)")
    ap.add_argument("--skip-llama", action="store_true")
    ap.add_argument("--skip-kiwix", action="store_true")
    ap.add_argument("--skip-kitmap", action="store_true")
    ap.add_argument("--skip-fonts", action="store_true")
    ap.add_argument("--skip-pdfjs", action="store_true")
    args = ap.parse_args()

    plats = ["macos-arm64", "windows-x64", "linux-x64"] if args.platform == "all" else [args.platform]
    for plat in plats:
        print(f"=== Preparing runtimes for {plat} ===")
        if not args.skip_kitmap:
            build_kitmap(plat, args.dest)
        if not args.skip_llama:
            install_llama(plat, args.dest)
        if not args.skip_kiwix:
            install_kiwix(plat, args.dest)
    if not args.skip_fonts:
        install_map_fonts(args.dest)
    if not args.skip_pdfjs:
        subprocess.run([sys.executable, str(ROOT / "scripts/prepare_pdf_reader.py")], check=True)
    print("Runtimes ready.")


if __name__ == "__main__":
    main()
