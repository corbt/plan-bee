#!/usr/bin/env python3
"""Download offline map tiles, terrain, OSM place search index, and facility overlays from config/site.json.

Prerequisites on PATH:
  - pmtiles      (`brew install pmtiles` or github.com/protomaps/go-pmtiles)
  - osmium       (`brew install osmium-tool` / `apt install osmium-tool`)
  - curl or Python urllib

Reads bounding box, OSM extract URLs, and center coordinates from config/site.json.
"""

from __future__ import annotations

import argparse
import io
import json
import math
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROTOMAPS_BUILDS_URL = "https://build-metadata.protomaps.dev/builds.json"
MAPTERHORN_PLANET = "https://download.mapterhorn.com/planet.pmtiles"
GEONAMES_CITIES = "https://download.geonames.org/export/dump/cities1000.zip"
GEONAMES_ADMIN1 = "https://download.geonames.org/export/dump/admin1CodesASCII.txt"


def latest_protomaps_url() -> str:
    req = urllib.request.Request(PROTOMAPS_BUILDS_URL, headers={"User-Agent": "plan-bee-maps"})
    with urllib.request.urlopen(req, timeout=30) as r:
        builds = json.load(r)
    latest = sorted(b["key"] for b in builds if b.get("key", "").endswith(".pmtiles"))[-1]
    return f"https://build.protomaps.com/{latest}"


def download(url: str, dest: Path) -> None:
    if dest.is_file() and dest.stat().st_size > 0:
        print(f"  [skip] {dest.name}")
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    curl = shutil.which("curl")
    print(f"  [get]  {url} -> {dest.name}", flush=True)
    if curl:
        subprocess.run([curl, "-L", "-C", "-", "--fail", "-o", str(part), url], check=True)
    else:
        req = urllib.request.Request(url, headers={"User-Agent": "plan-bee-maps"})
        with urllib.request.urlopen(req, timeout=120) as r, part.open("wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
    part.rename(dest)


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    a = (
        math.sin(math.radians(lat2 - lat1) / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    )
    return 7918.0 * math.asin(min(1.0, math.sqrt(a)))


def build_overlays(pbfs: list[Path], cfg: dict, dest_root: Path, local_miles: float) -> None:
    osmium = shutil.which("osmium")
    if not osmium:
        print("  [skip] overlays: `osmium` not found on PATH")
        return
    overlays_dir = dest_root / "maps/overlays"
    overlays_dir.mkdir(parents=True, exist_ok=True)
    make_overlay = ROOT / "apps/maps/src/make_overlay.py"
    with tempfile.TemporaryDirectory(prefix="planbee-ov-") as td:
        td_path = Path(td)
        regional_seqs = []
        local_seqs = []
        for pbf in pbfs:
            reg_pbf = td_path / (pbf.stem + ".reg.pbf")
            reg_seq = td_path / (pbf.stem + ".reg.geojsonseq")
            subprocess.run(
                [osmium, "tags-filter", "--overwrite", "-o", str(reg_pbf), str(pbf),
                 "nwr/amenity=hospital,fire_station,police", "nwr/emergency=ambulance_station"],
                check=True,
            )
            subprocess.run(
                [osmium, "export", "--overwrite", "-o", str(reg_seq), "-f", "geojsonseq", str(reg_pbf)],
                check=True,
            )
            regional_seqs.append(str(reg_seq))

            loc_pbf = td_path / (pbf.stem + ".loc.pbf")
            loc_seq = td_path / (pbf.stem + ".loc.geojsonseq")
            subprocess.run(
                [osmium, "tags-filter", "--overwrite", "-o", str(loc_pbf), str(pbf),
                 "nwr/amenity=hospital,clinic,pharmacy,fire_station,police,library,townhall,community_centre,shelter",
                 "nwr/healthcare=clinic,urgent_care"],
                check=True,
            )
            subprocess.run(
                [osmium, "export", "--overwrite", "-o", str(loc_seq), "-f", "geojsonseq", str(loc_pbf)],
                check=True,
            )
            local_seqs.append(str(loc_seq))

        reg_out = overlays_dir / "regional-hospitals-fire-police.geojson"
        subprocess.run([sys.executable, str(make_overlay), str(reg_out), *regional_seqs], check=True)

        tmp_loc = td_path / "all-local.geojson"
        subprocess.run([sys.executable, str(make_overlay), str(tmp_loc), *local_seqs], check=True)
        raw = json.loads(tmp_loc.read_text(encoding="utf-8"))
        center = cfg["map"]["center"]
        clat, clon = float(center["lat"]), float(center["lon"])
        nearby = []
        for ft in raw.get("features", []):
            lon, lat = ft["geometry"]["coordinates"][:2]
            d = haversine_miles(clat, clon, lat, lon)
            if d <= local_miles:
                nearby.append((d, ft))
        nearby.sort(key=lambda x: (0 if x[1]["properties"].get("type") == "hospital" else 1, x[0]))
        loc_name = cfg["map"].get("facilities_overlay") or "local-facilities.geojson"
        loc_out = overlays_dir / loc_name
        loc_out.write_text(
            json.dumps({"type": "FeatureCollection", "features": [ft for _, ft in nearby]}, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"  [ok] {len(nearby)} nearby facilities -> {loc_out}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dest", type=Path, default=ROOT, help="Kit root directory (default: repo root)")
    ap.add_argument("--maxzoom", type=int, default=15, help="Max vector basemap zoom (default 15)")
    ap.add_argument("--terrain-zoom", type=int, default=12, help="Max terrain elevation zoom (default 12)")
    ap.add_argument("--local-miles", type=float, default=12.0, help="Radius for local-facilities.geojson")
    ap.add_argument("--skip-tiles", action="store_true", help="Skip PMTiles basemap/terrain extraction")
    ap.add_argument("--skip-search", action="store_true", help="Skip OSM + GeoNames places.sqlite build")
    ap.add_argument("--skip-overlays", action="store_true", help="Skip GeoJSON facility overlay generation")
    ap.add_argument("--dry-run", action="store_true", help="Print planned commands without executing")
    args = ap.parse_args()

    cfg = json.loads((ROOT / "config/site.json").read_text(encoding="utf-8"))
    m = cfg["map"]
    bbox = m["bbox"]
    bbox_str = f"{bbox['west']},{bbox['south']},{bbox['east']},{bbox['north']}"
    slug = m.get("region_slug") or "region"

    if args.dry_run:
        print(f"Region: {slug} | bbox: {bbox_str} | center: {m['center']}")
        print("OSM extracts:", m.get("osm_extracts", []))
        return

    tiles_dir = args.dest / "maps/tiles"
    tiles_dir.mkdir(parents=True, exist_ok=True)

    if not args.skip_tiles:
        pmtiles = shutil.which("pmtiles")
        if not pmtiles:
            raise SystemExit("`pmtiles` CLI not found on PATH. Install with `brew install pmtiles`.")
        src_url = latest_protomaps_url()
        print("Using Protomaps build:", src_url)
        reg_tile = tiles_dir / f"basemap@{slug}-z{args.maxzoom}.pmtiles"
        world_tile = tiles_dir / "basemap@world-z8.pmtiles"
        terrain_tile = tiles_dir / f"terrain@{slug}-z{args.terrain_zoom}.pmtiles"
        if not reg_tile.is_file():
            subprocess.run([pmtiles, "extract", src_url, str(reg_tile), f"--bbox={bbox_str}", f"--maxzoom={args.maxzoom}"], check=True)
        if not world_tile.is_file():
            subprocess.run([pmtiles, "extract", src_url, str(world_tile), "--maxzoom=8"], check=True)
        if not terrain_tile.is_file():
            subprocess.run([pmtiles, "extract", MAPTERHORN_PLANET, str(terrain_tile), f"--bbox={bbox_str}", f"--maxzoom={args.terrain_zoom}"], check=True)

    osm_dir = args.dest / "maps/osm"
    pbfs: list[Path] = []
    region_args: list[str] = []
    for ext in m.get("osm_extracts", []):
        fname = ext["url"].rsplit("/", 1)[-1]
        pbf = osm_dir / fname
        download(ext["url"], pbf)
        pbfs.append(pbf)
        region_args.append(f"{ext['label']}={pbf}")

    if not args.skip_search and pbfs:
        if not shutil.which("osmium"):
            raise SystemExit("`osmium` not found on PATH. Install with `brew install osmium-tool`.")
        gdir = args.dest / "maps/geonames"
        gdir.mkdir(parents=True, exist_ok=True)
        download(GEONAMES_ADMIN1, gdir / "admin1CodesASCII.txt")
        if not (gdir / "cities1000.txt").is_file():
            zpath = gdir / "cities1000.zip"
            download(GEONAMES_CITIES, zpath)
            with zipfile.ZipFile(zpath) as zf:
                zf.extract("cities1000.txt", gdir)
        search_out = args.dest / "maps/search/places.sqlite"
        search_out.parent.mkdir(parents=True, exist_ok=True)
        countries = ",".join(m.get("geonames_countries") or ["US", "CA", "MX"])
        skips = ",".join(f"{cc}:{st}" for cc, st in (m.get("geonames_skip") or []))
        cmd = [
            sys.executable,
            "-I",
            str(ROOT / "apps/maps/src/build_search.py"),
            str(search_out),
            str(gdir),
            *region_args,
            "--countries",
            countries,
        ]
        if skips:
            cmd += ["--skip", skips]
        subprocess.run(cmd, check=True)

    if not args.skip_overlays and pbfs:
        build_overlays(pbfs, cfg, args.dest, args.local_miles)

    print("Offline maps build complete.")


if __name__ == "__main__":
    main()
