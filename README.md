# Plan Bee

An offline emergency reference kit with a local AI assistant, offline Wikipedia & survival library, interactive offline maps, and a built-in nutrition calculator — designed to run completely without internet on a laptop or external USB SSD.

Plan Bee is built as a **reusable template** that you (or your AI coding agent) can clone, customize for your city and household, and populate with offline Wikipedia, regional maps, curated emergency manuals, and open-weight local LLMs.

## What's Inside

- **Offline AI Assistant (`harness/kit.py` + `llama.cpp`)** — Grounded in your offline library via tool calls (`library_search`, `library_read`, `library_calculate`, `library_nutrition_check`, `map_search`, `wikipedia_search`). Every answer links straight to the cited PDF page, Wikipedia article, or map pin. Conversations persist on disk in an ExFAT-safe SQLite FTS5 database (`data/chats.sqlite`).
  - Defaults to **Qwen4 35B-A3B** (`UD-IQ4_NL`) on 28 GB+ RAM machines, and **Qwen3.5 9B** (`UD-Q4_K_XL`) on 12–27 GB machines.
- **Unified Offline Library (`kiwix-serve` + SQLite FTS5)** — Search across Wikipedia, medical encyclopedias (MDWiki, WikiMed, MedlinePlus, NHS Medicines, Hesperian *Where There Is No Doctor*, MSF, WHO, IFRC), water/sanitation/food safety guides, iFixit, Appropedia, Stack Exchange, and your own household manuals. Runs independently of the LLM (`Ctrl+K` / `⌘K`).
- **Interactive Offline Maps (`apps/maps/src/` `kitmap` + MapLibre)** — Vector street basemaps (Protomaps), elevation hillshade & contour lines (Mapterhorn), offline address/place search (`places.sqlite` from OpenStreetMap + GeoNames), and clickable local facility overlays (hospitals, fire stations, pharmacies, libraries).
- **Zero-App Fallback (`START-HERE.html`)** — Direct offline links to your printable emergency contact sheet, outage food guide, medical manuals, and radio frequencies even if you can't run the local server.
- **100% Local & Private** — Everything binds to `127.0.0.1`, runs with `LLAMA_ARG_OFFLINE=1`, and makes zero outbound network calls at runtime.

---

## Quick Start with an AI Agent (Recommended)

This repository includes an [`AGENTS.md`](AGENTS.md) playbook so any coding agent (Claude Code, Codex, Gemini/Antigravity, Cursor, etc.) can customize and build your kit end-to-end:

1. Create a **private** repository on GitHub (e.g. `you/plan-bee-private`) — see [Why a private fork?](#recommended-workflow-create-a-private-fork) below.
2. Tell your agent:
   > *"Clone `corbt/plan-bee`, read `AGENTS.md`, and set it up as my private fork (`<you>/plan-bee-private`) customized for `<your city, state>`. Include my emergency contacts, nearby hospitals, local radio stations, offline maps, and `[standard|full]` Wikipedia. Also add manuals for my `<generator / power station / heater / water filter>`."*

---

## Recommended Workflow: Create a Private Fork

We strongly recommend maintaining your personal Plan Bee as a **lightweight private fork** of `corbt/plan-bee`:

- **Keep it private:** GitHub forks of public repos are forced public. Instead, create a new private repo and track `corbt/plan-bee` as `upstream`:
  ```bash
  git clone --origin upstream https://github.com/corbt/plan-bee.git plan-bee-private
  cd plan-bee-private
  git remote add origin git@github.com:<you>/plan-bee-private.git
  git push -u origin main
  ```
- **Add your own household gear & supplies:** Put owner's manuals (PDFs for your generator, power station, propane heater, camp stove, water filter, radio) and a `Household-Inventory.md` file inside `library/household/`. Plan Bee automatically indexes them with boosted priority and tells the local LLM to check your actual gear and inventory when answering questions (e.g., *"How many days will my propane tanks last running the generator 3 hours a day?"* or *"What oil weight does my generator take?"*).
- **Stay lightweight:** `.gitignore` keeps huge downloadable archives (ZIMs, GGUF models, PMTiles, SQLite indexes, platform binaries) out of git, so your private repo stays tiny (~5–30 MB) and easy to sync with `git fetch upstream && git merge upstream/main`.

See [`docs/CUSTOMIZING.md`](docs/CUSTOMIZING.md) for the full step-by-step guide.

---

## Manual Setup Overview

Plan Bee ships with a public placeholder configuration for **Bellevue, Washington** (`config/site.json`).

```bash
# 1. Customize config/site.json for your city, contacts, hospitals, radio & map bbox
# 2. Regenerate START-HERE.html, maps/viewer/site.json, and printable PDFs
python3 scripts/render_site.py
python3 scripts/make_contacts.py     # pip install reportlab
python3 scripts/make_food.py

# 3. Build kitmap & download offline runtimes (llama.cpp, kiwix-tools, map fonts, PDF.js)
python3 scripts/download_runtimes.py

# 4. Download offline Wikipedia & reference ZIMs (minimal ~10 GB | standard ~28 GB | full ~155 GB)
python3 scripts/download_zims.py --profile standard --latest

# 5. Download curated public-domain emergency PDFs (~2.5 GB)
python3 scripts/download_pdfs.py

# 6. Download local LLM weights (light ~6 GB | main ~33 GB | all ~39 GB)
python3 scripts/download_models.py --model all

# 7. Extract offline regional maps, terrain, place search index & nearby facility overlays
python3 scripts/build_maps.py

# 8. Build the SQLite FTS5 search index & Markdown source transcriptions
python3 scripts/build_index.py       # pip install pymupdf (and optionally libzim)

# 9. Launch Plan Bee!
./Open\ Plan\ Bee.command            # macOS (Windows: OPEN PLAN BEE.bat | Linux: ./open-plan-bee.sh)
```

Verify everything works with:

```bash
python3 scripts/smoke_test.py --chat
```

---

## Storage Tiers

| Tier | ZIMs | PDFs | Maps (1 region) | AI Models | Total | Fits on |
|---|---|---|---|---|---|---|
| **Compact** | `minimal` (~10 GB) | Core (~2.5 GB) | ~3 GB | `light` 9B (6 GB) | **~22 GB** | Any laptop SSD / 64 GB USB |
| **Standard** | `standard` (~28 GB) | Core (~2.5 GB) | ~4 GB | `all` 35B + 9B (39 GB) | **~75 GB** | Laptop SSD / 128 GB USB |
| **Full** | `full` (~155 GB, full Wikipedia w/ images) | Core + extras (~3.5 GB) | ~5 GB | `all` 35B + 9B (39 GB) | **~205 GB** | 256 GB USB SSD |
| **Complete** | `full` + `extras` (~200+ GB) | All (~4 GB) | Multi-region (~10–40 GB) | `all` + optional models | **~300–500 GB** | 512 GB–1 TB USB SSD |

---

## Repository Layout

- `config/site.json` — Single source of truth for location, emergency contacts, hospitals, radio stations, map bounding box, OSM extracts, and example prompts.
- `harness/` — Local Python HTTP server (`kit.py`), cross-platform runtime launcher (`launcher.py`), offline search/calculator/nutrition tools (`library-mcp/library_mcp.py`), SQLite chat store (`chat_store.py`), system prompt, and web UI (`harness/ui/`).
- `apps/maps/src/` — Lightweight Go offline PMTiles + SQLite FTS5 map server (`kitmap`) and OSM index builders.
- `maps/viewer/` — Offline MapLibre GL JS viewer with hillshade, contour lines, coordinate/elevation measurement, and GeoJSON facility overlays.
- `manifests/` — Curated URLs & SHA-256 checksums for Kiwix ZIM profiles, universal emergency PDFs, nutrition guides, and regional example PDFs.
- `scripts/` — Setup, download, map extraction, indexing, USB drive overlay sync, and smoke-test scripts.
- `library/local/` & `library/household/` — Your local contact sheets, local plans, and (in a private fork) household equipment manuals & supply inventory.
- `library/nutrition/` — Offline USDA SR Legacy nutrient table, US DRI targets by age, deficiency timelines, `gapcheck.py`, and interactive HTML nutrient calculator.

---

## Safety & Limitations

- **Always verify medical doses and life-safety steps against the linked source pages.** Local LLMs are helpful for triage and fast lookup, but they can still make mistakes.
- **Offline maps and directories are point-in-time snapshots.** They cannot show bridge damage, road closures, active shelters, or open hospitals during an event.
- **In an immediate life-threatening emergency, call 911 (or your local emergency number) if phone service is available.**

## License

Code and scripts written for Plan Bee are licensed under the [MIT License](LICENSE). Third-party libraries, offline Kiwix collections, OpenStreetMap/Protomaps/Mapterhorn data, government/NGO PDFs, and open-weight LLM models remain under their respective licenses.
