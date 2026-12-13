#!/usr/bin/env python3
"""Sync config/site.json into START-HERE.html, maps/viewer/site.json, and Windows launchers."""

from __future__ import annotations

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_config(root: Path = ROOT) -> dict:
    return json.loads((root / "config/site.json").read_text(encoding="utf-8"))


def render_map_site_json(cfg: dict, root: Path = ROOT) -> None:
    m = cfg.get("map", {})
    payload = {
        "home_label": m.get("home_label") or f"Back to {cfg.get('location', {}).get('city', 'home')}",
        "center": m.get("center") or {"lat": 47.6144, "lon": -122.1923, "zoom": 12},
    }
    dest = root / "maps/viewer/site.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def render_bat_launchers(cfg: dict, root: Path = ROOT) -> None:
    loc = cfg.get("location", {})
    place = ", ".join(x for x in (loc.get("city"), loc.get("state") or loc.get("country")) if x) or "Offline Guide"
    name = cfg.get("name", "Plan Bee")
    for rel, extra_arg, suffix in [
        ("OPEN PLAN BEE.bat", "", ""),
        ("Help/Compatibility.bat", " --cpu", " (Compatibility mode)"),
    ]:
        cd_target = "%~dp0." if rel == "OPEN PLAN BEE.bat" else "%~dp0.."
        body = (
            "@echo off\r\n"
            "setlocal\r\n"
            f"title {name} - Offline guide{suffix}\r\n"
            f'cd /d "{cd_target}"\r\n'
            "echo.\r\n"
            f"echo    {name}   -   {place}\r\n"
            "echo.\r\n"
            "echo    Your guide will open in your browser. No internet is needed.\r\n"
            "echo    Please keep this window open. Press Ctrl+C here to stop.\r\n"
            "echo    If it does not open, type http://127.0.0.1:8095 in your browser.\r\n"
            "echo.\r\n"
            'if exist "apps\\python\\windows-x64\\python.exe" (\r\n'
            f'  "apps\\python\\windows-x64\\python.exe" -I -B -X utf8 "harness\\kit.py"{extra_arg}\r\n'
            ") else (\r\n"
            f'  python -B -X utf8 "harness\\kit.py"{extra_arg}\r\n'
            ")\r\n"
            "if errorlevel 1 (\r\n"
            "  echo If the guide did not open, double-click START-HERE.html for the maps and documents.\r\n"
            "  pause\r\n"
            ")\r\n"
        )
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(body.encode("utf-8"))


def _link_list(items: list[tuple[str, str]], root: Path) -> str:
    rows = []
    for href, label in items:
        rows.append(f'    <a href="{html.escape(href)}">{html.escape(label)}</a>')
    return "\n".join(rows)


def render_start_here(cfg: dict, root: Path = ROOT) -> None:
    loc = cfg.get("location", {})
    contacts = cfg.get("contacts", {})
    name = cfg.get("name", "Plan Bee")
    tagline = cfg.get("tagline", "Your offline emergency guide")
    eyebrow = loc.get("eyebrow") or " · ".join(
        x for x in (loc.get("city"), loc.get("state") or loc.get("country")) if x
    )
    sheet = contacts.get("sheet_filename", "Emergency-contacts.pdf")
    emergency_num = contacts.get("emergency_number", "911")
    edition = cfg.get("edition_date", "2026")

    radio_spans = "\n".join(
        f"    <span>{html.escape(r.get('station', ''))} {html.escape(r.get('frequency', ''))}</span>"
        for r in contacts.get("radio", [])
    )

    # Include links to household docs if present in this kit/fork
    household_links = []
    hh_dir = root / "library/household"
    if hh_dir.is_dir():
        for p in sorted(hh_dir.rglob("*")):
            if p.is_file() and not p.name.startswith(".") and p.name.lower() != "readme.md" and p.suffix.lower() in (".pdf", ".md", ".html"):
                rel = p.relative_to(root).as_posix()
                household_links.append((rel, p.stem.replace("-", " ").replace("_", " ")))

    household_card = ""
    if household_links:
        shown = household_links[:6]
        household_card = f"""
  <section class="card">
    <h2>Household &amp; equipment</h2>
{_link_list(shown, root)}
  </section>"""

    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(name)} · Start here</title>
<link rel="icon" href="harness/ui/assets/mark.svg" type="image/svg+xml">
<style>
@font-face{{font-family:"Source Sans";src:url("harness/ui/assets/source-sans-3-latin-wght-normal.woff2") format("woff2");font-weight:200 900;font-display:swap}}
@font-face{{font-family:"Source Serif";src:url("harness/ui/assets/source-serif-4-latin-wght-normal.woff2") format("woff2");font-weight:200 900;font-display:swap}}
:root{{
  color-scheme:light;
  --bg:#f6f5f1;--surface:#ffffff;--surface-subtle:#efede7;--border-subtle:#e5e2d9;--border:#d4d0c5;
  --ink:#191c1b;--text:#2e3230;--muted:#5f6460;
  --accent:#1d5948;--accent-strong:#144336;--accent-tint:#e6f0ec;--accent-border:#bfd6cd;
  --red:#b23421;--red-tint:#fbece8;--red-border:#ecc1b7;
  --shadow:0 2px 8px rgba(24,22,16,.05),0 1px 2px rgba(24,22,16,.04);
  --sans:"Source Sans","Segoe UI",system-ui,sans-serif;--serif:"Source Serif",Georgia,serif;
}}
@media(prefers-color-scheme:dark){{
  :root{{
    color-scheme:dark;
    --bg:#131516;--surface:#1b1e1f;--surface-subtle:#222627;--border-subtle:#292e30;--border:#3a4042;
    --ink:#f3f2ee;--text:#dadad4;--muted:#9a9f9b;
    --accent:#82c7ac;--accent-strong:#a2d9c2;--accent-tint:rgba(130,199,172,.13);--accent-border:rgba(130,199,172,.28);
    --red:#f19684;--red-tint:rgba(241,150,132,.14);--red-border:rgba(241,150,132,.3);
    --shadow:0 2px 10px rgba(0,0,0,.28);
  }}
}}
*{{box-sizing:border-box}}
body{{margin:0 auto;max-width:920px;padding:clamp(20px,4vw,44px) 20px 56px;background:var(--bg);color:var(--text);font:16.5px/1.5 var(--sans);-webkit-font-smoothing:antialiased}}
h1,h2{{font-family:var(--serif);font-optical-sizing:auto;font-weight:570;line-height:1.16;color:var(--ink);margin:0}}
h1{{font-size:clamp(36px,5.8vw,50px);letter-spacing:-.04em}}
h2{{font-size:21px;letter-spacing:-.02em}}
p{{margin:.5rem 0}}
a{{color:var(--accent);text-underline-offset:3px;text-decoration-thickness:1px}}
a:hover{{color:var(--accent-strong)}}
b,strong{{color:var(--ink);font-weight:630}}
header{{display:flex;align-items:center;justify-content:space-between;gap:20px;padding-bottom:24px;border-bottom:1px solid var(--border-subtle)}}
.brand-row{{display:flex;align-items:center;gap:12px;margin-bottom:8px}}
.brand-row img{{width:38px;height:38px;border-radius:50%}}
.eyebrow{{font-size:12px;letter-spacing:.08em;text-transform:uppercase;font-weight:680;color:var(--accent)}}
.tagline{{margin-top:6px;font-size:18px;color:var(--muted)}}
.hero-art{{width:min(260px,36%);height:auto;border-radius:14px;flex-shrink:0}}
.launch-card{{margin-top:24px;padding:20px 22px;background:var(--surface);border:1px solid var(--border-subtle);border-radius:16px;box-shadow:var(--shadow)}}
.launch-card h2{{margin-bottom:8px}}
.launch-actions{{display:flex;flex-wrap:wrap;align-items:center;gap:12px;margin-top:14px}}
.btn{{display:inline-flex;align-items:center;gap:8px;padding:9px 16px;border-radius:10px;background:var(--accent);color:#fff;font-weight:620;font-size:15px;text-decoration:none}}
.btn:hover{{background:var(--accent-strong);color:#fff}}
@media(prefers-color-scheme:dark){{.btn{{color:#10241d}}.btn:hover{{color:#10241d}}}}
.alert{{margin-top:16px;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px 18px;padding:14px 18px;border-radius:14px;background:var(--red-tint);border:1px solid var(--red-border);color:var(--red)}}
.alert b{{color:inherit;font-size:17px}}
.alert a{{color:inherit;font-weight:640;white-space:nowrap}}
.section-intro{{margin:28px 0 14px;color:var(--muted);font-size:15.5px}}
.grid{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}
.card{{background:var(--surface);border:1px solid var(--border-subtle);border-radius:16px;padding:18px 20px;box-shadow:var(--shadow)}}
.card h2{{margin-bottom:10px;padding-bottom:10px;border-bottom:1px solid var(--border-subtle)}}
.card a{{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:8px 0;text-decoration:none;color:var(--text);font-weight:530;border-bottom:1px solid var(--border-subtle)}}
.card a:last-child{{border-bottom:0;padding-bottom:2px}}
.card a::after{{content:"→";color:var(--muted);font-size:14px;flex-shrink:0}}
.card a:hover{{color:var(--accent)}}
.card a:hover::after{{color:var(--accent)}}
.help{{margin-top:24px;padding:18px 20px;background:var(--surface-subtle);border:1px solid var(--border-subtle);border-radius:16px;font-size:15px;color:var(--muted)}}
.radio{{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}}
.radio span{{padding:4px 10px;border-radius:99px;background:var(--surface);border:1px solid var(--border-subtle);font-size:13.5px;color:var(--ink);font-weight:560}}
details{{margin-top:14px;padding-top:12px;border-top:1px solid var(--border-subtle)}}
summary{{cursor:pointer;font-size:16px;color:var(--ink);font-weight:620}}
details p{{margin:.7rem 0}}
footer{{margin-top:24px;font-size:14px;color:var(--muted);display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px}}
@media(max-width:680px){{
  header{{flex-direction:column;align-items:flex-start}}
  .hero-art{{display:none}}
  .grid{{grid-template-columns:1fr}}
}}
@media print{{
  body{{font-size:11pt;padding:0;background:#fff;color:#000}}
  .card,.launch-card,.alert,.help{{box-shadow:none;border-color:#ccc;background:#fff;color:#000}}
  a{{text-decoration:none;color:#000}}
  .help details,.launch-actions{{display:none}}
}}
</style>
</head>
<body>
<header>
  <div>
    <div class="brand-row">
      <img src="harness/ui/assets/mark.svg" alt="" width="38" height="38">
      <span class="eyebrow">{html.escape(eyebrow)}</span>
    </div>
    <h1>{html.escape(name)}</h1>
    <p class="tagline">{html.escape(tagline)}</p>
  </div>
  <img class="hero-art" src="harness/ui/assets/landscape.svg" width="260" alt="">
</header>

<section class="launch-card">
  <h2>Open the full guide</h2>
  <p><b>Mac:</b> double-click <b>Open Plan Bee.command</b>. <b>Windows:</b> double-click <b>OPEN PLAN BEE.bat</b>. <b>Linux:</b> run <code>./open-plan-bee.sh</code>. Leave the terminal window open — {html.escape(name)} opens in your browser with offline <b>Chat</b>, searchable <b>Library</b> (including Wikipedia), and interactive <b>Maps</b>.</p>
  <div class="launch-actions">
    <a class="btn" href="http://127.0.0.1:8095/">Return to {html.escape(name)} →</a>
    <span style="font-size:14px;color:var(--muted)">Use this link if the guide is already running.</span>
  </div>
</section>

<aside class="alert">
  <b>For immediate danger, call {html.escape(emergency_num)}.</b>
  <a href="library/local/{html.escape(sheet)}">Open &amp; print emergency contacts →</a>
</aside>

<p class="section-intro">Direct offline links — these files open immediately even if you can’t start the full guide.</p>

<div class="grid">
  <section class="card">
    <h2>Power &amp; water</h2>
    <a href="library/pdf/shelter-heating-energy/RedCross-Power-Outage-Safety-Checklist.pdf">What to do in a power outage</a>
    <a href="library/local/Food-after-a-power-outage.pdf">What to keep or throw away after an outage</a>
    <a href="library/pdf/water-sanitation/CDC-Make-Water-Safe-During-an-Emergency.pdf">Making water safe to drink</a>
    <a href="library/pdf/water-sanitation/RDPO-Emergency-Toilet-Guidebook-2025.pdf">When the toilet won’t flush</a>
  </section>

  <section class="card">
    <h2>Health &amp; home</h2>
    <a href="library/pdf/medical/Hesperian-Where-There-Is-No-Doctor-2025.pdf">Where There Is No Doctor</a>
    <a href="library/pdf/first-aid-wilderness/IFRC-International-First-Aid-Resuscitation-Education-Guidelines-2020.pdf">First aid &amp; resuscitation guidelines</a>
    <a href="library/pdf/medical/ASPR-TRACIE-Planned-Power-Outages-Electricity-Dependent-People.pdf">Medical equipment during outages</a>
    <a href="library/pdf/wildfire-smoke-heat/EPA-Cleaner-Air-Room-Factsheet-2026.pdf">A cleaner room during wildfire smoke</a>
    <a href="library/pdf/house-safety/CDC-After-Disaster-Safety-Pages-2026.pdf">Going home after a disaster</a>
  </section>

  <section class="card">
    <h2>Food &amp; nutrition</h2>
    <a href="library/local/Food-after-a-power-outage.pdf">Food after a power outage</a>
    <a href="library/nutrition/nutrient-calculator.html">Offline nutrient calculator</a>
    <a href="library/nutrition/dri/dri-by-age.html">Daily nutrient targets by age</a>
    <a href="library/pdf/food-storage/FEMA-Red-Cross-Food-and-Water-in-an-Emergency.pdf">Emergency food and water</a>
  </section>{household_card}
</div>

<section class="help">
  <p>Maps cannot show current closures or open shelters. Check important information in the original documents — the AI assistant can make mistakes.</p>
  <div class="radio">
{radio_spans}
  </div>
  <details>
    <summary>Using the drive for the first time</summary>
    <p>Try the guide before you need it. Print the contact sheet and write down your meeting place and out-of-area contact.</p>
    <p>The assistant starts only when you ask a question; on a slower computer it can take a moment. On computers with 28 GB+ of memory, {html.escape(name)} defaults to Qwen4 35B; on 12–27 GB computers, it uses Qwen3.5 9B automatically. For immediate reference, open the guides above.</p>
    <p>On Windows, if chat fails, close the console window first, open the <b>Help</b> folder and double-click <b>Compatibility.bat</b> to run without graphics acceleration.</p>
    <p>To finish, close the browser tab, click the terminal window and press <b>Ctrl+C</b>. Safely eject external drives before unplugging.</p>
  </details>
</section>

<footer>
  <span>{html.escape(edition)} · {html.escape(name)} Offline Kit</span>
  <a href="docs/Sources.html">Local sources &amp; online alert sign-ups →</a>
</footer>
</body>
</html>
"""
    (root / "START-HERE.html").write_text(page, encoding="utf-8")


def main() -> None:
    cfg = load_config()
    render_map_site_json(cfg)
    render_bat_launchers(cfg)
    render_start_here(cfg)
    print("Rendered START-HERE.html, maps/viewer/site.json, and Windows launchers from config/site.json.")


if __name__ == "__main__":
    main()
