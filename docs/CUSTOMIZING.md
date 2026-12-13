# Customizing Plan Bee for Your Location & Household

Plan Bee ships with a working placeholder configuration for **Bellevue, Washington** so you can inspect how every file fits together. The recommended way to build your own kit is to create a **private fork** so you can keep your local contacts, equipment manuals, and supply inventory in git while pulling upstream UI and harness improvements from `corbt/plan-bee`.

---

## 1. Create Your Private Fork

Because GitHub forces forks of public repositories to stay public, create a **new private repository** (for example `you/plan-bee-private`) and track `corbt/plan-bee` as `upstream`:

```bash
# 1. Create an empty private repo on GitHub (e.g. you/plan-bee-private)
# 2. Clone the public template with upstream remote
git clone --origin upstream https://github.com/corbt/plan-bee.git plan-bee-private
cd plan-bee-private

# 3. Point origin to your private repository
git remote add origin git@github.com:<you>/plan-bee-private.git
git push -u origin main
```

Later, whenever `corbt/plan-bee` gets UI or harness updates, pull them cleanly:

```bash
git fetch upstream
git merge upstream/main
```

Because your location and household customizations live in `config/site.json`, `docs/Sources.html`, `maps/overlays/`, `library/local/`, and `library/household/`, upstream merges stay clean and low-conflict.

---

## 2. Edit `config/site.json`

Every location-specific setting flows from `config/site.json`:

| Field | What it controls |
|---|---|
| `location` | City, county, state/country, UI badge, local library shelf label, and AI system-prompt context |
| `map.center` & `map.home_label` | Initial map center, zoom level, and "Back to …" button |
| `map.bbox` & `map.region_slug` | Bounding box extracted from Protomaps (streets) and Mapterhorn (terrain elevation) |
| `map.osm_extracts` | Geofabrik `.osm.pbf` URL(s) for offline address/place search and facility overlays (browse https://download.geofabrik.de/) |
| `contacts` | Emergency number (911/999/112), utilities, poison control, nearby ERs with lat/lon pins, local AM/FM/NOAA radio frequencies |
| `examples` | The 3 starter prompts shown on the Chat home screen |
| `household` | Optional `enabled: true` and short `prompt_note` summarizing what's in `library/household/` |

After editing `config/site.json`, regenerate all derived files:

```bash
python3 scripts/render_site.py
python3 scripts/make_contacts.py   # requires `pip install reportlab`
python3 scripts/make_food.py       # optional: rebuilds the outage food guide
```

Update `docs/Sources.html` with links to your local emergency alert sign-ups and agency source pages.

---

## 3. Add Your Household Equipment Manuals & Supplies (Recommended!)

Drop your own gear manuals and inventory inside **`library/household/`** (committed to your private repo — never to a public repo!):

- **Owner's manuals (PDFs):** your exact generator, portable power station, propane heater, camp stove, water filter, solar panels, GMRS/ham radio, home transfer switch, etc.
- **`Household-Inventory.md`:** what water, food staples, fuel tanks, power gear, medical kits, and radios you actually have on hand. See `library/household/README.md` for a template.
- **Local government plans (PDFs):** put your city/county emergency management plan, flood/evacuation/snow maps, or neighborhood info center flyers in `library/local/plans/`.

When `scripts/build_index.py` runs, every document in `library/household/` and `library/local/` is indexed into SQLite FTS5 with boosted search priority, and `harness/kit.py` automatically informs the offline LLM to consult your manuals and inventory when you ask about your gear or supplies.

---

## 4. Download Offline Content & Runtimes

Install build prerequisites (macOS example with Homebrew):

```bash
brew install go aria2 pmtiles osmium-tool
pip install pymupdf reportlab libzim
```

*(Note: `aria2` is optional but strongly recommended for multi-mirror ZIM downloads with checksum verification. `libzim` is optional and only needed to index PDFs embedded inside ZIM archives like `zimgit-*`.)*

Run the download scripts for the size tier you want:

```bash
# 1. Build kitmap + download llama.cpp, kiwix-tools, map fonts, and PDF.js fallback
python3 scripts/download_runtimes.py

# 2. Download offline Wikipedia + reference ZIMs
#    Profiles: minimal (~10 GB), standard (~28 GB), full (~155 GB w/ full Wikipedia)
python3 scripts/download_zims.py --profile standard --latest

# 3. Download curated public-domain emergency PDFs (~2.5 GB)
python3 scripts/download_pdfs.py

# 4. Download offline AI models
#    Options: light (~6 GB, 16 GB RAM), main (~33 GB, 32 GB+ RAM), all (~39 GB)
python3 scripts/download_models.py --model all

# 5. Build offline maps, terrain, place search index, and nearby facility overlays
python3 scripts/build_maps.py

# 6. Index all PDFs, local docs, household docs, and ZIM-embedded PDFs
python3 scripts/build_index.py
```

---

## 5. Run & Verify

Launch Plan Bee:

- **macOS:** double-click `Open Plan Bee.command` (or `./Open\ Plan\ Bee.command --no-browser`)
- **Linux:** `./open-plan-bee.sh`
- **Windows:** double-click `OPEN PLAN BEE.bat` (or `Help/Compatibility.bat` for CPU-only mode)

Then run the verification suite in another terminal:

```bash
python3 scripts/smoke_test.py
python3 scripts/smoke_test.py --chat
```

---

## 6. Deploying to an External USB SSD (Optional)

If you keep your large downloaded files (`models/`, `library/zim/`, `maps/tiles/`) on an external exFAT SSD or a separate local directory (e.g. `~/Emergency-Kit`), you can keep your private git repo lightweight (~10–30 MB) and push code/config/manual updates onto the drive anytime without touching the large archives:

```bash
python3 scripts/sync_to_kit.py /Volumes/EMERGENCY
python3 scripts/build_index.py /Volumes/EMERGENCY
```

**Tip for exFAT drives:** Download large ZIM and GGUF files to your internal SSD first, then copy them to the exFAT drive; multi-connection downloaders like `aria2c` can stall when writing randomly into large files directly on exFAT.

---

## 7. Yearly Maintenance

Once a year while the internet is working:

1. Recheck local emergency phone numbers, hospitals, and radio stations in `config/site.json`, then re-run `scripts/render_site.py` and `scripts/make_contacts.py`.
2. Update `library/household/Household-Inventory.md` as your gear or food/water storage changes.
3. Re-run `scripts/download_zims.py --latest`, `scripts/build_maps.py`, and `scripts/build_index.py`.
4. Test the drive offline (turn off Wi-Fi!) and verify you can search Wikipedia, pan the map, and get a cited chat answer.
