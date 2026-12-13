#!/usr/bin/env python3
"""Nutrition gap check: daily food list vs. DRI targets (offline).

Usage (from the library/nutrition folder):
  python3 tools/gapcheck.py child_4_8 "Rice, white, long-grain, regular, raw, enriched=130" "Beans, pinto, mature seeds, raw=75"
Each food is "<exact or partial USDA SR Legacy description>=<grams per day>".
Groups: child_1_3 child_4_8 boy_9_13 girl_9_13 boy_14_18 girl_14_18 man_19_50 woman_19_50 pregnancy_19_50 lactation_19_50
Data: food-composition/foods-key-nutrients.csv (USDA SR Legacy) and dri/dri-by-age.csv.
"""
import csv, os, sys
here = os.path.dirname(os.path.abspath(__file__)); base = os.path.dirname(here)
FOODS = os.path.join(base, "food-composition", "foods-key-nutrients.csv"); DRI = os.path.join(base, "dri", "dri-by-age.csv")
def num(x):
    try: return float(str(x).split("-")[0])
    except: return None
def main(group, items):
    foods = list(csv.DictReader(open(FOODS, encoding="utf-8")))
    target, ul, unit, name = {}, {}, {}, {}
    for r in csv.DictReader(open(DRI, encoding="utf-8")):
        k = r["key"]
        if r["measure"] in ("RDA", "AI"): target[k] = num(r[group]); unit[k] = r["unit"]; name[k] = r["nutrient"]
        elif r["measure"] == "UL": ul[k] = (num(r[group]), r["unit"])
    keys = [c for c in foods[0].keys() if c.endswith(("_g", "_mg", "_ug", "_kcal")) and c != "common_portion_g"]
    tot = {k: 0.0 for k in keys}; missing = {k: [] for k in keys}
    print(f"Group: {group}\nFoods per day:")
    for it in items:
        desc, g = it.rsplit("=", 1); g = float(g)
        d = desc.lower(); words = d.replace(",", " ").split()
        m = [f for f in foods if f["description"].lower() == d]
        if not m:  # contiguous text match first, else all words present
            m = [f for f in foods if d in f["description"].lower()] or [f for f in foods if all(w in f["description"].lower() for w in words)]
            m.sort(key=lambda f: (not f["description"].lower().startswith(words[0]), len(f["description"])))
        if not m: sys.exit(f"No food matches: {desc}")
        f = m[0]; print(f"  {g:7.0f} g  {f['description']}" + (f"   (matched 1 of {len(m)})" if len(m) > 1 else ""))
        for k in keys:
            v = num(f[k])
            if v is None: missing[k].append(f["description"][:30])
            else: tot[k] += v * g / 100
    print(f"\nEnergy: {tot['energy_kcal']:.0f} kcal\n")
    print(f"{'Nutrient':32} {'Intake':>9} {'Target':>9} {'% target':>9}  Status")
    for k in keys:
        if k not in target or target[k] is None: continue
        pct = 100 * tot[k] / target[k] if target[k] else 0
        st = "LOW (<50%)" if pct < 50 else ("short (50-99%)" if pct < 100 else "ok")
        if k in ul and ul[k][0] and tot[k] > ul[k][0]:
            if any(w in ul[k][1] for w in ("supplemental", "synthetic", "preformed")): st += f"  (over UL {ul[k][0]:g}, but that UL covers {ul[k][1].split(' ',1)[1]} only)"
            else: st += f"  ABOVE UL {ul[k][0]:g}!"
        note = ""
        if missing[k]:
            note = f"  [no USDA data for {len(missing[k])} of {len(items)} foods: total is a MINIMUM]"
            if len(missing[k]) == len(items): st, note = "UNKNOWN (no USDA data)", ""
        print(f"{name[k]+' ('+unit[k].split('/')[0]+')':32} {tot[k]:9.1f} {target[k]:9.1f} {pct:8.0f}%  {st}{note}")
if __name__ == "__main__":
    if len(sys.argv) < 3: print(__doc__); sys.exit(1)
    main(sys.argv[1], sys.argv[2:])
