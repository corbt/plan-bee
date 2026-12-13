# Agent Setup Guide for Plan Bee

If a user asked you to set up **Plan Bee** for their own location and household, follow this playbook. Everything is designed so you can customize the kit cleanly without touching core application code.

## Before You Start: Ask the User

Confirm these four things (make reasonable assumptions if the user already told you):

1. **Location:** City, county, state/province, and country (to look up real local emergency contacts, utilities, nearest ERs, AM/FM/NOAA radio stations, map bounding box, and Geofabrik OSM extract URL).
2. **Private repo:** Whether they want to set up a private repository (recommended: e.g. `<user>/plan-bee-private` with `corbt/plan-bee` as `upstream`) so personal contacts, supplies, and manuals are never pushed publicly.
3. **Storage budget & RAM:**
   - **ZIM profile:** `minimal` (~10 GB, Simple Wikipedia + core medical/disaster), `standard` (~28 GB, Simple Wikipedia + 35 core collections), or `full` (~155 GB, Full English Wikipedia with images + core collections).
   - **AI models:** `light` (~6 GB, Qwen3.5 9B for 16 GB RAM), `main` (~33 GB, Qwen4 35B-A3B for 32 GB+ RAM), or `all` (~39 GB, both).
4. **Household equipment & supplies (optional, private fork only):** Do they have a generator, power station, propane heater, camp stove, water filter, radio, or supply inventory? If so, download the official PDF manuals into `library/household/` and summarize their supplies in `library/household/Household-Inventory.md`.

## Step-by-Step Playbook

### 1. Set Up a Private Fork (Do Not Commit Private Info to a Public Fork)

GitHub forks of public repos are always public. Instead, create a new **private** repo and point `upstream` to `corbt/plan-bee`:

```bash
git remote rename origin upstream
git remote add origin <user-private-repo-url>
```

### 2. Research Local Emergency Data & Update `config/site.json`

Look up verified, current official sources for the user's location and update `config/site.json`:

- `location`: `city`, `county`, `state`, `state_abbr`, `country`, `region_label`, `eyebrow`, `prompt_context`, `search_strip_places`.
- `map.center`: Use a **public landmark** (city hall or downtown center), NOT the user's home address.
- `map.bbox`: Choose a practical regional bounding box (`west`, `south`, `east`, `north`) covering their state/metro + evacuation routes (typically 4°–8° wide).
- `map.osm_extracts`: Find the matching Geofabrik `.osm.pbf` URL(s) at `https://download.geofabrik.de/` and list them with short labels (e.g. `CO`, `TX`, `CA`). Set `map.geonames_countries` and `map.geonames_skip` accordingly.
- `contacts`: Verify emergency dispatch (911 / text-to-911 availability), regional poison center, electric & gas utilities, water/sewer utility, police non-emergency, 2–3 closest Emergency Rooms (exact address, phone, lat/lon), and local AM/FM emergency news stations + NOAA Weather Radio frequency.
- `examples`: Tailor the 3 homepage prompts (e.g. local FM radio prompt, power outage food safety, sanitation, or local hazard).
- `smoke_test`: Update `place_query`, `expected_hospitals`, `chat_question`, and `chat_expect` to match their location.

Also update `docs/Sources.html` with the official links you verified, and optionally download local city/county emergency plans (PDFs) into `library/local/plans/`.

### 3. Add Household Manuals & Inventory (Private Repo Only)

If the user provided gear/supplies:
- Place official owner's manual PDFs in `library/household/` (keep filenames descriptive, e.g. `Portable-Generator-Owners-Manual.pdf`).
- Write `library/household/Household-Inventory.md` (see `library/household/README.md` for template). Avoid sensitive OPSEC details (exact cash amounts, firearm details, or exact home street address if not needed).
- Set `"household": {"enabled": true, "prompt_note": "..."}` in `config/site.json`.

### 4. Render Derived Files & Printable Contact Sheet

```bash
python3 scripts/render_site.py
python3 scripts/make_contacts.py   # requires reportlab
python3 scripts/make_food.py       # optional
```

### 5. Download Runtimes, Offline Library, Models & Maps

Check prerequisites (`go`, `pmtiles`, `osmium`, `aria2c`, `pymupdf`, `reportlab`, optional `libzim`), then run:

```bash
python3 scripts/download_runtimes.py
python3 scripts/download_zims.py --profile standard --latest
python3 scripts/download_pdfs.py
python3 scripts/download_models.py --model all
python3 scripts/build_maps.py
python3 scripts/build_index.py
```

Note: `scripts/download_zims.py`, `scripts/download_pdfs.py`, `scripts/download_models.py`, and `scripts/build_maps.py` all support `--dry-run` so you can preview sizes and URLs before starting large downloads.

### 6. Verify Offline

Start Plan Bee with `--no-browser` and run the config-driven smoke test:

```bash
./Open\ Plan\ Bee.command --no-browser &
python3 scripts/smoke_test.py
python3 scripts/smoke_test.py --chat
```

### 7. Optional: Deploy to an External SSD

If the user keeps their large assets on a USB SSD (e.g. `/Volumes/EMERGENCY`), copy the large directories (`models/`, `library/zim/`, `library/pdf/`, `maps/tiles/`, `maps/search/`, `apps/`) once, and use `scripts/sync_to_kit.py <dest>` + `scripts/build_index.py <dest>` whenever code, config, or household docs change.
