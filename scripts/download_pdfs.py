#!/usr/bin/env python3
"""Download the curated offline PDF reference library from manifests/*.tsv.

By default downloads universal public-domain / open-access emergency references
(`manifests/pdfs-core.tsv` and `manifests/nutrition.tsv`). Pass --include-wa-example
to also download the Bellevue / Washington State regional example PDFs.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def fetch_one(row: dict, dest_root: Path, verify_sha: bool) -> tuple[str, str]:
    rel = row["relative_path"]
    url = row["source_url"]
    expected = (row.get("sha256") or "").strip().lower()
    out = dest_root / rel
    if out.is_file() and out.stat().st_size > 0:
        if not verify_sha or not expected or sha256_file(out) == expected:
            return "skip", rel
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(out.suffix + ".part")
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; PlanBeeKit/1.0)",
            "Accept": "application/pdf,*/*",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            with tmp.open("wb") as f:
                while chunk := r.read(1 << 18):
                    f.write(chunk)
        if verify_sha and expected:
            got = sha256_file(tmp)
            if got != expected:
                # Upstream government PDFs occasionally get updated in place; keep the file but warn.
                tmp.rename(out)
                return "warn-sha", f"{rel} (upstream file changed since manifest date)"
        tmp.rename(out)
        return "ok", rel
    except (OSError, urllib.error.URLError) as e:
        tmp.unlink(missing_ok=True)
        return "fail", f"{rel}: {e}"


def load_rows(paths: list[Path]) -> list[dict]:
    rows = []
    for p in paths:
        if not p.is_file():
            continue
        with p.open(encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f, delimiter="\t"):
                if r.get("source_url", "").startswith("http"):
                    rows.append(r)
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dest", type=Path, default=ROOT, help="Kit root directory (default: repo root)")
    ap.add_argument("--include-wa-example", action="store_true", help="Also download the WA/PNW example PDFs")
    ap.add_argument("--skip-nutrition", action="store_true", help="Skip WHO/NIH/StatPearls nutrition PDFs")
    ap.add_argument("--category", default="", help="Only download paths containing this substring (e.g. medical)")
    ap.add_argument("--jobs", type=int, default=6, help="Concurrent downloads")
    ap.add_argument("--no-verify", action="store_true", help="Skip SHA-256 check")
    ap.add_argument("--dry-run", action="store_true", help="List files without downloading")
    args = ap.parse_args()

    manifests = [ROOT / "manifests/pdfs-core.tsv"]
    if not args.skip_nutrition:
        manifests.append(ROOT / "manifests/nutrition.tsv")
    if args.include_wa_example:
        manifests.append(ROOT / "manifests/pdfs-example-wa.tsv")

    rows = load_rows(manifests)
    if args.category:
        rows = [r for r in rows if args.category.lower() in r["relative_path"].lower()]

    if args.dry_run:
        total_bytes = sum(int(r["size_bytes"]) for r in rows if (r.get("size_bytes") or "").isdigit())
        print(f"{len(rows)} PDFs ({total_bytes / (1 << 30):.2f} GB) -> {args.dest}")
        for r in rows[:25]:
            print(" ", r["relative_path"])
        if len(rows) > 25:
            print(f"  … and {len(rows) - 25} more")
        return

    counts = {"ok": 0, "skip": 0, "warn-sha": 0, "fail": 0}
    failures = []
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futs = [pool.submit(fetch_one, r, args.dest, not args.no_verify) for r in rows]
        for fut in as_completed(futs):
            st, msg = fut.result()
            counts[st] += 1
            if st == "fail":
                failures.append(msg)
                print(f"  [FAIL] {msg}", file=sys.stderr, flush=True)
            elif st == "warn-sha":
                print(f"  [WARN] {msg}", flush=True)
            elif st == "ok":
                print(f"  [ok]   {msg}", flush=True)

    print(
        f"\nDone: {counts['ok']} downloaded, {counts['skip']} already present, "
        f"{counts['warn-sha']} updated upstream, {counts['fail']} failed."
    )
    if failures:
        print("Some upstream links moved or timed out; re-run or replace broken links as needed.")


if __name__ == "__main__":
    main()
