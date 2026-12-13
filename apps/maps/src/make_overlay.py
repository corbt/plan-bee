#!/usr/bin/env python3
"""geojsonseq files (osmium export) -> point GeoJSON overlay with type/name/address/phone. usage: make_overlay.py OUT IN..."""
import json, sys
def rep(g):
    c = g["coordinates"]; t = g["type"]
    if t == "Point": return c[:2]
    ring = c[0] if t == "Polygon" else max((p[0] for p in c), key=len) if t == "MultiPolygon" else c
    xs = [p[0] for p in ring]; ys = [p[1] for p in ring]
    return [round(sum(xs)/len(xs), 6), round(sum(ys)/len(ys), 6)]
out, seen = [], set()
for fn in sys.argv[2:]:
    for line in open(fn):
        line = line.strip().lstrip("\x1e")
        if not line: continue
        f = json.loads(line); p = f["properties"]
        typ = p.get("amenity") or ("ambulance_station" if p.get("emergency") == "ambulance_station" else None)
        if not typ: continue
        pt = rep(f["geometry"])
        key = (p.get("name"), typ, round(pt[0], 3), round(pt[1], 3))
        if key in seen: continue
        seen.add(key)
        addr = " ".join(x for x in [p.get("addr:housenumber"), p.get("addr:street")] if x)
        if p.get("addr:city"): addr = (addr + ", " if addr else "") + p["addr:city"]
        props = {"type": typ, "name": p.get("name") or typ.replace("_", " ").title()}
        for k, v in (("address", addr), ("phone", p.get("phone") or p.get("contact:phone")), ("emergency_dept", p.get("emergency") if typ == "hospital" else None),
                     ("operator", p.get("operator")), ("source", "OpenStreetMap (ODbL), Nov 2026")):
            if v: props[k] = v
        out.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": pt}, "properties": props})
json.dump({"type": "FeatureCollection", "features": out}, open(sys.argv[1], "w"))
print(len(out), "features ->", sys.argv[1])
