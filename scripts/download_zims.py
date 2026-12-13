#!/usr/bin/env python3
"""Download offline Wikipedia and Kiwix ZIM collections into library/zim/.

Profiles:
  minimal  (~10 GB)  Simple English Wikipedia + core medical, water, food & disaster ZIMs
  standard (~28 GB)  Simple English Wikipedia + all 35 core survival/medical/repair/cooking ZIMs
  full     (~155 GB) Standard core + full English Wikipedia with images (127 GB)
  extras   (+45 GB)  Optional STEM Stack Exchanges, mechanics, electronics, LibreTexts, etc.

Pass --latest to look up the newest available build of each ZIM from library.kiwix.org
instead of the pinned dates in manifests/zims-*.txt.

Uses aria2c if installed (recommended: supports .meta4 mirrors + checksum verification),
otherwise falls back to resumable HTTP downloads via Python.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFESTS = ROOT / "manifests"
CATALOG_URL = "https://library.kiwix.org/catalog/v2/entries?lang=eng&count=-1"


def read_manifest(path: Path) -> list[str]:
    urls = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            urls.append(line)
    return urls


def resolve_latest(urls: list[str]) -> list[str]:
    print("Fetching latest Kiwix catalog from library.kiwix.org…", flush=True)
    req = urllib.request.Request(CATALOG_URL, headers={"User-Agent": "plan-bee-downloader"})
    with urllib.request.urlopen(req, timeout=60) as r:
        root = ET.fromstring(r.read())
    ns = {"a": "http://www.w3.org/2005/Atom"}
    # Map stem prefix (e.g. wikipedia_en_all_maxi) -> newest .meta4 URL
    latest: dict[str, str] = {}
    for entry in root.findall("a:entry", ns):
        for link in entry.findall("a:link", ns):
            if link.get("rel") == "http://opds-spec.org/acquisition/open-access":
                href = link.get("href", "")
                if href.endswith(".meta4"):
                    fname = href.rsplit("/", 1)[-1]
                    prefix = re.sub(r"_\d{4}-\d{2}[a-z]?\.zim\.meta4$", "", fname)
                    prev = latest.get(prefix, "")
                    if href > prev:
                        latest[prefix] = href
    resolved = []
    for u in urls:
        fname = u.rsplit("/", 1)[-1]
        prefix = re.sub(r"_\d{4}-\d{2}[a-z]?\.zim\.meta4$", "", fname)
        if prefix in latest:
            if latest[prefix] != u:
                print(f"  updated {fname} -> {latest[prefix].rsplit('/', 1)[-1]}")
            resolved.append(latest[prefix])
        else:
            resolved.append(u)
    return resolved


def download_python(url: str, dest_dir: Path) -> None:
    direct = url[:-6] if url.endswith(".meta4") else url
    fname = direct.rsplit("/", 1)[-1]
    out = dest_dir / fname
    part = dest_dir / (fname + ".part")
    if out.is_file():
        print(f"  [skip] {fname}")
        return
    existing = part.stat().st_size if part.is_file() else 0
    headers = {"User-Agent": "plan-bee-downloader"}
    if existing:
        headers["Range"] = f"bytes={existing}-"
    req = urllib.request.Request(direct, headers=headers)
    print(f"  [get]  {fname} (from {existing:,} bytes)…", flush=True)
    with urllib.request.urlopen(req, timeout=120) as r:
        mode = "ab" if existing and r.status == 206 else "wb"
        with part.open(mode) as fh:
            while chunk := r.read(1 << 20):
                fh.write(chunk)
    part.rename(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", choices=["minimal", "standard", "full", "extras"], default="standard")
    ap.add_argument("--dest", type=Path, default=ROOT / "library/zim", help="Output directory for .zim files")
    ap.add_argument("--latest", action="store_true", help="Resolve newest build dates from Kiwix catalog")
    ap.add_argument("--jobs", type=int, default=3, help="Parallel downloads (aria2c only)")
    ap.add_argument("--dry-run", action="store_true", help="Print URLs without downloading")
    args = ap.parse_args()

    urls: list[str] = []
    if args.profile == "minimal":
        urls = read_manifest(MANIFESTS / "zims-minimal.txt")
    elif args.profile == "standard":
        urls = read_manifest(MANIFESTS / "zims-standard.txt")
    elif args.profile == "full":
        urls = [
            u for u in read_manifest(MANIFESTS / "zims-standard.txt")
            if "wikipedia_en-simple" not in u
        ] + read_manifest(MANIFESTS / "zims-full.txt")
    elif args.profile == "extras":
        urls = read_manifest(MANIFESTS / "zims-extras.txt")

    if args.latest:
        urls = resolve_latest(urls)

    if args.dry_run:
        for u in urls:
            print(u)
        print(f"\nTotal: {len(urls)} ZIM archives -> {args.dest}")
        return

    args.dest.mkdir(parents=True, exist_ok=True)
    aria = shutil.which("aria2c")
    if aria:
        tmp_list = args.dest / ".download-list.txt"
        tmp_list.write_text("\n".join(urls) + "\n", encoding="utf-8")
        try:
            cmd = [
                aria,
                "-i", str(tmp_list),
                "-d", str(args.dest),
                "--follow-metalink=mem",
                "-c",
                "--check-integrity=true",
                "-j", str(args.jobs),
                "-x", "4",
                "-s", "4",
                "--file-allocation=none",
                "--auto-file-renaming=false",
                "--allow-overwrite=false",
                "--retry-wait=10",
                "--max-tries=5",
                "--timeout=60",
            ]
            print("Running aria2c… (note: for exFAT USB drives, download to internal SSD first then copy)")
            subprocess.run(cmd, check=True)
        finally:
            tmp_list.unlink(missing_ok=True)
    else:
        print("Tip: install aria2c (`brew install aria2`) for faster mirror downloads + checksums.")
        for u in urls:
            download_python(u, args.dest)

    print(f"Done. ZIMs saved in {args.dest}")


if __name__ == "__main__":
    main()
