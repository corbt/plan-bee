#!/usr/bin/env python3
"""Generate the printable 1-page emergency contact sheet PDF from config/site.json.

Requires ReportLab (`pip install reportlab`).
"""

from __future__ import annotations

import json
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parent.parent


def build_contacts_pdf(root: Path = ROOT) -> Path:
    cfg = json.loads((root / "config/site.json").read_text(encoding="utf-8"))
    loc = cfg.get("location", {})
    contacts = cfg.get("contacts", {})
    out_name = contacts.get("sheet_filename") or "Emergency-contacts.pdf"
    out_path = root / "library/local" / out_name
    out_path.parent.mkdir(parents=True, exist_ok=True)

    c = canvas.Canvas(str(out_path), pagesize=(612, 792), invariant=True)
    sheet_title = contacts.get("sheet_title") or f"{loc.get('city', 'Local')} emergency contacts"
    c.setTitle(f"{sheet_title} | Emergency numbers and meeting plan")

    navy = "#143849"
    teal = "#00655F"
    red = "#9D2E20"
    gray = "#415B64"

    def fit_text(x, y, s, size=12, bold=False, col=navy, right=False, max_w=536):
        c.setFillColor(HexColor(col))
        font = "Helvetica" + ("-Bold" if bold else "")
        cur = size
        while cur > 8 and c.stringWidth(s, font, cur) > max_w:
            cur -= 0.5
        c.setFont(font, cur)
        (c.drawRightString if right else c.drawString)(x, 792 - y, s)

    def rule(y, x=38):
        c.setStrokeColor(HexColor("#9FB6B7"))
        c.line(x, 792 - y, 574, 792 - y)

    header_left = "    /    ".join(
        x.upper() for x in (loc.get("city"), loc.get("state") or loc.get("country")) if x
    ) or "LOCAL EMERGENCY CONTACTS"
    fit_text(38, 44, header_left, 10, True, teal, max_w=360)
    fit_text(574, 44, str(cfg.get("edition_date", "2026")).upper(), 10, True, gray, right=True, max_w=160)
    fit_text(38, 82, sheet_title, 26, True, max_w=536)

    # 911 banner
    c.setFillColor(HexColor("#FBEEE8"))
    c.roundRect(38, 792 - 163, 536, 62, 8, fill=1, stroke=0)
    fit_text(51, 145, str(contacts.get("emergency_number", "911")), 34, True, red, max_w=75)
    fit_text(132, 127, contacts.get("emergency_headline", "Fire, medical emergency or immediate danger"), 15, True, red, max_w=430)
    fit_text(132, 147, contacts.get("emergency_note", "Give your exact location first."), 11.5, False, navy, max_w=430)

    # Directory rows
    y = 193
    directory = contacts.get("directory") or []
    step = min(53, max(40, int(205 / max(1, len(directory)))))
    for row in directory[:5]:
        fit_text(38, y, row.get("label", ""), 14.5, True, max_w=350)
        fit_text(574, y, row.get("phone", ""), 15, True, teal, right=True, max_w=175)
        fit_text(38, y + 17, row.get("note") or row.get("short_note") or "", 11.5, False, gray, max_w=536)
        rule(y + step - 22)
        y += step

    # Hospitals
    y = max(y + 10, 409)
    fit_text(38, y, "EMERGENCY ROOMS", 11, True, teal)
    y += 25
    for hosp in (contacts.get("hospitals") or [])[:3]:
        fit_text(38, y, hosp.get("name", ""), 14.5, True, max_w=360)
        fit_text(574, y, hosp.get("phone", ""), 14.5, True, teal, right=True, max_w=165)
        fit_text(38, y + 17, hosp.get("pdf_address") or hosp.get("address") or "", 11.5, False, navy, max_w=536)
        y += 44
    fit_text(
        38,
        y,
        "Call 911 for a medical emergency. Maps cannot confirm open roads or hospital access.",
        11.5,
        True,
        red,
        max_w=536,
    )
    rule(y + 13)

    # Radio
    y += 34
    fit_text(38, y, "RADIO UPDATES", 11, True, teal)
    y += 20
    radios = contacts.get("radio") or []
    am_fm = [f"{r['station']} {r['frequency']}" for r in radios if r.get("band", "").upper() != "NOAA"]
    noaa = [r for r in radios if r.get("band", "").upper() == "NOAA"]
    if am_fm:
        fit_text(38, y, "Local news on a regular radio     /     " + "     /     ".join(am_fm), 12.5, True, max_w=536)
        y += 19
    if noaa:
        note = noaa[0].get("note") or f"{noaa[0]['station']} {noaa[0]['frequency']} requires a weather-band radio."
        fit_text(38, y, note, 11.5, False, navy, max_w=536)
        y += 17
    fit_text(
        38,
        y,
        "Programming can change. Confirm local instructions and shelter locations before traveling.",
        11.5,
        False,
        navy,
        max_w=536,
    )

    # Hand fill-in section
    y = max(y + 24, 632)
    fit_text(38, y, "FILL IN BY HAND    /    KEEP A PRINTED COPY BY THE PHONE", 11, True, teal)
    for offset, label in [(27, "My address"), (59, "Family contact"), (91, "Meeting place")]:
        if y + offset < 742:
            fit_text(38, y + offset, label, 13, True)
            rule(y + offset + 2, 156)

    footer = contacts.get("sources_footer") or "Verify all local numbers and radio stations yearly."
    fit_text(38, 758, footer, 9, False, gray, max_w=536)
    c.save()
    return out_path


if __name__ == "__main__":
    p = build_contacts_pdf()
    print("Wrote", p)
