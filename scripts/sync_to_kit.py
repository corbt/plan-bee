#!/usr/bin/env python3
"""Overlay this Plan Bee repo (code, config, local docs, household docs) onto an
existing kit directory or external drive without deleting downloaded models, ZIMs,
map tiles, search databases, or saved chats.

Usage:
  python3 scripts/sync_to_kit.py /path/to/Emergency-Kit
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

COPY_DIRS = [
    "config",
    "docs",
    "harness/library-mcp",
    "harness/ui",
    "maps/overlays",
    "maps/viewer",
    "library/local",
    "library/household",
]

COPY_FILES = [
    "START-HERE.html",
    "OPEN PLAN BEE.bat",
    "Open Plan Bee.command",
    "open-plan-bee.sh",
    "Help/Compatibility.bat",
    "harness/kit.py",
    "harness/launcher.py",
    "harness/selection.py",
    "harness/chat_store.py",
    "harness/models.conf",
    "harness/search-exclude.txt",
    "harness/system-prompt.md",
]


def overlay_dir(src: Path, dst: Path) -> int:
    count = 0
    if not src.is_dir():
        return 0
    for p in src.rglob("*"):
        if "__pycache__" in p.parts or p.name.startswith("."):
            continue
        rel = p.relative_to(src)
        target = dst / rel
        if p.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, target)
            count += 1
    return count


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dest", type=Path, help="Target kit root (e.g. ~/Emergency-Kit or /Volumes/EMERGENCY)")
    args = ap.parse_args()

    dest = args.dest.expanduser().resolve()
    if not dest.is_dir():
        raise SystemExit(f"Target directory does not exist: {dest}")

    total = 0
    for rel in COPY_FILES:
        src = ROOT / rel
        if src.is_file():
            dst = dest / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            total += 1
    for rel in COPY_DIRS:
        total += overlay_dir(ROOT / rel, dest / rel)

    print(f"Synced {total} files into {dest} (preserved models, ZIMs, map tiles, indexes, and chats).")
    print("If you added or updated local/household documents, stop Plan Bee and run:")
    print(f"  python3 scripts/build_index.py {dest}")


if __name__ == "__main__":
    main()
