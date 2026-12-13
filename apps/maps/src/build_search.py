#!/usr/bin/env python3
"""Build the offline map search index (SQLite FTS5) from Geofabrik OSM extracts + GeoNames.

usage: python3 -I build_search.py OUT.sqlite GEONAMES_DIR REGION=path.osm.pbf [REGION=path.osm.pbf ...]
  REGION is a short label used in result details, e.g. WA, OR, ID, BC.
Requires `osmium` on PATH.
"""
import json, math, os, sqlite3, subprocess, sys, tempfile, collections

FILTERS = [
    "nwr/place", "nwr/amenity", "nwr/shop", "nwr/tourism", "nwr/leisure=park,nature_reserve,playground,sports_centre,stadium,golf_course,marina,swimming_pool,pitch",
    "nwr/natural=peak,volcano,spring,bay,beach,glacier,cape,saddle,water,wetland", "nwr/water", "w/waterway=river,stream,canal",
    "w/highway", "nwr/addr:housenumber", "nwr/healthcare", "nwr/emergency", "nwr/office=government",
    "nwr/man_made=water_tower,water_works,reservoir_covered,lighthouse", "nwr/railway=station,halt", "nwr/public_transport=station",
    "nwr/aeroway=aerodrome,helipad", "nwr/historic", "nwr/landuse=cemetery,reservoir", "nwr/building=hospital,school,church,fire_station,government,civic",
    "nwr/boundary=national_park,protected_area", "nwr/power=plant,substation", "nwr/mountain_pass",
]
PLACE_IMP = {"city": 3.0, "town": 2.5, "village": 2.0, "suburb": 1.6, "borough": 1.6, "quarter": 1.3, "neighbourhood": 1.2,
             "hamlet": 1.2, "locality": 0.8, "island": 1.5, "islet": 0.8, "county": 2.0, "state": 3.0, "isolated_dwelling": 0.3}
PLACE_ZOOM = {"city": 11, "town": 12.5, "village": 13.5, "suburb": 13.5, "neighbourhood": 14.5, "hamlet": 14, "locality": 14,
              "island": 12, "county": 9, "state": 6}
IMPORTANT_AMENITY = {"hospital": 1.8, "fire_station": 1.5, "police": 1.3, "clinic": 1.0, "pharmacy": 1.0, "doctors": 0.8,
                     "school": 0.9, "library": 0.9, "townhall": 1.0, "shelter": 0.6, "community_centre": 0.9, "drinking_water": 0.4,
                     "fuel": 0.8, "marketplace": 0.8, "place_of_worship": 0.6, "university": 1.2, "college": 1.0}
MAJOR_HWY = {"motorway": 1.2, "trunk": 1.1, "primary": 1.0, "secondary": 0.9, "tertiary": 0.8}


def rep_point(geom):
    t, c = geom["type"], geom["coordinates"]
    if t == "Point":
        return c[0], c[1]
    if t == "LineString":
        return tuple(c[len(c) // 2][:2])
    if t == "MultiLineString":
        line = max(c, key=len)
        return tuple(line[len(line) // 2][:2])
    if t == "Polygon":
        ring = c[0]
    elif t == "MultiPolygon":
        ring = max((p[0] for p in c), key=len)
    else:
        return None
    xs = [p[0] for p in ring]; ys = [p[1] for p in ring]
    return sum(xs) / len(xs), sum(ys) / len(ys)


def bbox_zoom(geom):
    """rough zoom to fit a polygon/line"""
    pts = []
    def walk(c):
        if isinstance(c[0], (int, float)):
            pts.append(c)
        else:
            for x in c:
                walk(x)
    walk(geom["coordinates"])
    if len(pts) < 2:
        return None
    w = max(p[0] for p in pts) - min(p[0] for p in pts)
    h = max(p[1] for p in pts) - min(p[1] for p in pts)
    span = max(w, h * 1.5, 1e-5)
    return max(3, min(17, math.log2(360 / span) - 0.5))


class PlaceGrid:
    """nearest settlement lookup for 'detail' context"""
    def __init__(self):
        self.cells = collections.defaultdict(list)
    def add(self, lon, lat, name, rank):
        self.cells[(int(lon * 10), int(lat * 10))].append((lon, lat, name, rank))
    def nearest(self, lon, lat):
        best, bd = None, 1e9
        cx, cy = int(lon * 10), int(lat * 10)
        for r in (1, 2, 4):
            for dx in range(-r, r + 1):
                for dy in range(-r, r + 1):
                    for (x, y, n, rank) in self.cells.get((cx + dx, cy + dy), ()):
                        d = math.hypot((x - lon) * math.cos(math.radians(lat)), y - lat) / rank
                        if d < bd:
                            bd, best = d, n
            if best:
                return best
        return None


def osm_features(pbf, tmpdir):
    filt = os.path.join(tmpdir, os.path.basename(pbf) + ".filtered.pbf")
    subprocess.run(["osmium", "tags-filter", "--overwrite", "-o", filt, pbf] + FILTERS, check=True)
    p = subprocess.Popen(["osmium", "export", filt, "-f", "geojsonseq", "-x", "print_record_separator=false",
                          "--geometry-types=point,linestring,polygon", "-a", "type,id", "-u", "type_id"],
                         stdout=subprocess.PIPE, bufsize=1 << 20)
    for line in p.stdout:
        line = line.strip()
        if line:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue
    p.wait()
    os.remove(filt)


def main():
    import argparse

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out", help="Output SQLite path (e.g. maps/search/places.sqlite)")
    ap.add_argument("gdir", help="Directory containing GeoNames cities1000.txt and admin1CodesASCII.txt")
    ap.add_argument("regions", nargs="+", help="REGION=path.osm.pbf pairs (e.g. WA=maps/osm/washington-latest.osm.pbf)")
    ap.add_argument("--countries", default="US,CA,MX", help="Comma-separated ISO country codes to include from GeoNames (use ALL for worldwide)")
    ap.add_argument("--skip", default="", help="Comma-separated CC:STATE pairs to skip from GeoNames because OSM covers them (e.g. US:WA,US:OR)")
    ns = ap.parse_args()
    out, gdir, regions = ns.out, ns.gdir, [a.split("=", 1) for a in ns.regions]
    want_countries = None if ns.countries.upper() == "ALL" else {c.strip().upper() for c in ns.countries.split(",") if c.strip()}
    skip_geonames = {tuple(x.split(":", 1)) for x in ns.skip.split(",") if ":" in x}
    if os.path.exists(out):
        os.remove(out)
    db = sqlite3.connect(out)
    db.executescript("""
      PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF; PRAGMA page_size=4096;
      CREATE TABLE places(id INTEGER PRIMARY KEY, name TEXT, kind TEXT, detail TEXT, lat REAL, lon REAL, zoom REAL, importance REAL);
    """)
    rows = []
    seen_streets = {}
    seen_feat = set()
    tmpdir = tempfile.mkdtemp(prefix="kitsearch-")

    def flush():
        db.executemany("INSERT INTO places(name,kind,detail,lat,lon,zoom,importance) VALUES (?,?,?,?,?,?,?)", rows)
        rows.clear()

    # --- GeoNames: populated places >=1000 people for overview coverage ---
    admin1 = {}
    for line in open(os.path.join(gdir, "admin1CodesASCII.txt"), encoding="utf-8"):
        code, name = line.split("\t")[:2]
        admin1[code] = name
    US_ABBR = {"Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR", "California": "CA", "Colorado": "CO", "Connecticut": "CT", "Delaware": "DE", "District of Columbia": "DC", "Florida": "FL", "Georgia": "GA", "Hawaii": "HI", "Idaho": "ID", "Illinois": "IL", "Indiana": "IN", "Iowa": "IA", "Kansas": "KS", "Kentucky": "KY", "Louisiana": "LA", "Maine": "ME", "Maryland": "MD", "Massachusetts": "MA", "Michigan": "MI", "Minnesota": "MN", "Mississippi": "MS", "Missouri": "MO", "Montana": "MT", "Nebraska": "NE", "Nevada": "NV", "New Hampshire": "NH", "New Jersey": "NJ", "New Mexico": "NM", "New York": "NY", "North Carolina": "NC", "North Dakota": "ND", "Ohio": "OH", "Oklahoma": "OK", "Oregon": "OR", "Pennsylvania": "PA", "Rhode Island": "RI", "South Carolina": "SC", "South Dakota": "SD", "Tennessee": "TN", "Texas": "TX", "Utah": "UT", "Vermont": "VT", "Virginia": "VA", "Washington": "WA", "West Virginia": "WV", "Wisconsin": "WI", "Wyoming": "WY"}
    n_geo = 0
    for line in open(os.path.join(gdir, "cities1000.txt"), encoding="utf-8"):
        f = line.rstrip("\n").split("\t")
        cc = f[8]
        if want_countries is not None and cc not in want_countries:
            continue
        name, lat, lon, pop = f[1], float(f[4]), float(f[5]), int(f[14] or 0)
        st = admin1.get(f"{cc}.{f[10]}", "")
        st = US_ABBR.get(st, st)
        if (cc, st) in skip_geonames:
            continue  # covered in detail by OSM
        imp = 0.5 + math.log10(max(pop, 1)) / 3
        zoom = 10 if pop > 500000 else 11 if pop > 100000 else 12 if pop > 10000 else 13
        rows.append((name, "city" if pop > 50000 else "town", f"{st}, {cc} · pop. {pop:,}", lat, lon, zoom, imp))
        n_geo += 1
    flush()
    print("geonames places:", n_geo, flush=True)

    for label, pbf in regions:
        grid = PlaceGrid()
        feats = []
        n = 0
        for ft in osm_features(pbf, tmpdir):
            pr, g = ft.get("properties", {}), ft.get("geometry")
            if not g:
                continue
            pt = rep_point(g)
            if not pt:
                continue
            lon, lat = pt
            place = pr.get("place")
            if place and pr.get("name") and place in PLACE_IMP:
                grid.add(lon, lat, pr["name"], {"city": 4, "town": 3, "village": 2, "suburb": 1.5}.get(place, 1))
            feats.append((pr, g, lon, lat))
            n += 1
        print(label, "features:", n, flush=True)

        for pr, g, lon, lat in feats:
            name = pr.get("name")
            fk = (name or pr.get("addr:housenumber", "") + pr.get("addr:street", ""), round(lat, 4), round(lon, 4))
            if fk in seen_feat:
                continue
            seen_feat.add(fk)
            city = pr.get("addr:city") or grid.nearest(lon, lat) or ""
            ctx = f"{city}, {label}" if city else label
            place, amen, hwy = pr.get("place"), pr.get("amenity"), pr.get("highway")
            if place and name:
                rows.append((name, place, label, lat, lon, PLACE_ZOOM.get(place, 13), PLACE_IMP.get(place, 0.8)))
            elif hwy and name and g["type"] in ("LineString", "MultiLineString"):
                if hwy in ("footway", "steps", "path", "cycleway", "bridleway", "corridor", "elevator", "platform", "proposed", "construction", "bus_stop"):
                    if hwy != "path" and hwy != "footway":
                        continue
                key = (name.lower(), city.lower())
                if key in seen_streets:
                    continue
                seen_streets[key] = 1
                kind = "trail" if hwy in ("path", "footway", "bridleway") else "road" if hwy in MAJOR_HWY else "street"
                rows.append((name, kind, ctx, lat, lon, 15.5, MAJOR_HWY.get(hwy, 0.4)))
                if pr.get("ref") and hwy in MAJOR_HWY:
                    rk = (pr["ref"].lower(), city.lower())
                    if rk not in seen_streets:
                        seen_streets[rk] = 1
                        rows.append((pr["ref"], "highway", f"{name} · {ctx}", lat, lon, 14, 1.0))
            elif pr.get("addr:housenumber") and pr.get("addr:street") and not name:
                addr = f"{pr['addr:housenumber']} {pr['addr:street']}"
                acity = pr.get("addr:city") or city
                d = ", ".join(x for x in (acity, label, pr.get("addr:postcode", "")) if x)
                rows.append((addr, "address", d, lat, lon, 18, 0.0))
            elif name:
                kind = (amen or pr.get("shop") and "shop" or pr.get("tourism") or pr.get("leisure") or pr.get("natural")
                        or pr.get("healthcare") or pr.get("emergency") or pr.get("waterway") or pr.get("water")
                        or pr.get("man_made") or pr.get("railway") or pr.get("aeroway") or pr.get("historic")
                        or pr.get("landuse") or pr.get("building") or pr.get("boundary") or pr.get("power")
                        or pr.get("office") or ("pass" if pr.get("mountain_pass") else None) or "place")
                if kind in ("yes",):
                    kind = "building"
                det = ctx
                if pr.get("addr:housenumber") and pr.get("addr:street"):
                    det = f"{pr['addr:housenumber']} {pr['addr:street']}, {ctx}"
                if pr.get("ele") and kind in ("peak", "volcano", "saddle", "pass"):
                    try:
                        det = f"{round(float(pr['ele']) * 3.28084):,} ft · {det}"
                    except ValueError:
                        pass
                imp = IMPORTANT_AMENITY.get(amen, 0.6)
                if kind in ("peak", "volcano"):
                    imp = 1.0
                z = 16.5
                if g["type"] != "Point":
                    bz = bbox_zoom(g)
                    if bz:
                        z = min(z, bz)
                        if bz < 11:
                            imp += 0.8  # big features: lakes, parks, rivers
                rows.append((name, kind.replace("_", " "), det, lat, lon, z, imp))
            if len(rows) > 200000:
                flush()
        flush()
        del feats

    print("building FTS index…", flush=True)
    db.executescript("""
      CREATE VIRTUAL TABLE fts USING fts5(name, detail, content='places', content_rowid='id', tokenize='unicode61 remove_diacritics 2', prefix='2 3');
      INSERT INTO fts(rowid, name, detail) SELECT id, name, detail FROM places;
      INSERT INTO fts(fts) VALUES('optimize');
    """)
    db.commit()
    total = db.execute("SELECT count(*) FROM places").fetchone()[0]
    db.execute("VACUUM")
    db.close()
    print("done:", total, "rows ->", out)


if __name__ == "__main__":
    main()
