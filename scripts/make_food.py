#!/usr/bin/env python3
"""Create the print and search edition of the one-page outage food guide."""

from __future__ import annotations

import json
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parent.parent


def build_food_pdf(root: Path = ROOT) -> Path:
    cfg = {}
    cfg_path = root / "config/site.json"
    if cfg_path.is_file():
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    edition = str(cfg.get("edition_date", "2026")).upper()

    sources = [
        (
            "FoodSafety.gov",
            "Food safety during a power outage",
            "https://www.foodsafety.gov/food-safety-charts/food-safety-during-power-outage",
        ),
        (
            "CDC",
            "Keep food safe after an emergency",
            "https://www.cdc.gov/food-safety/foods/keep-food-safe-after-emergency.html",
        ),
    ]
    path = root / "library/local/Food-after-a-power-outage.pdf"
    path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(path), pagesize=(612, 792), invariant=True)
    c.setTitle("Food safety after a power outage")
    c.setAuthor("Plan Bee")
    ink, green, red, gray = "#173a31", "#185347", "#8C321E", "#40574D"

    def text(x, y, s, size=13, weight="Helvetica", color=ink, right=False):
        c.setFont(weight, size)
        c.setFillColor(HexColor(color))
        (c.drawRightString if right else c.drawString)(x, 792 - y, s)

    def rule(y):
        c.setStrokeColor(HexColor("#C7D4CF"))
        c.line(38, 792 - y, 574, 792 - y)

    def panel(y, h, color):
        c.setFillColor(HexColor(color))
        c.roundRect(38, 792 - y - h, 536, h, 9, fill=1, stroke=0)

    bold = "Helvetica-Bold"
    text(38, 44, "PLAN BEE     /     KITCHEN GUIDE", 10, bold, green)
    text(574, 44, edition, 10, bold, gray, right=True)
    text(38, 88, "Food after a power outage", 32, "Times-Bold")
    text(38, 116, "Keep the doors shut. Note the time the power went out.", 15, bold)
    panel(137, 82, "#ECF3EE")
    for x, kind, hours in [
        (54, "Refrigerator", "4 hours"),
        (216, "Half-full freezer", "24 hours"),
        (403, "Full freezer", "48 hours"),
    ]:
        text(x, 164, kind, 13, bold, green)
        text(x, 199, hours, 25, "Times-Bold")
    text(
        38,
        241,
        "Estimated cold storage time with the doors closed, starting at a safe temperature.",
        12,
        "Helvetica",
        gray,
    )
    text(38, 285, "Can I refreeze it?", 22, "Times-Bold")
    text(
        38,
        309,
        "For frozen fish (including salmon), other seafood, meat and poultry",
        14,
        bold,
    )
    rule(325)
    text(38, 351, "Refreeze", 14, bold, green)
    text(147, 351, "Ice crystals remain in the food, or a thermometer shows")
    text(147, 370, "it stayed at 40°F (4°C) or below. Texture may change.")
    rule(389)
    text(38, 415, "Throw away", 14, bold, red)
    text(147, 415, "The food was above 40°F for over two hours, or you cannot")
    text(147, 434, "tell whether it stayed safe. Cooling it again does not fix this.")
    rule(451)
    text(38, 478, "Ice cream and frozen yogurt", 13, bold)
    text(231, 478, "Discard if partly or fully thawed, even with ice crystals.", 13)
    text(38, 524, "What about the refrigerator?", 22, "Times-Bold")
    text(
        38,
        551,
        "After four hours without electricity or another cold source such as ice, discard",
    )
    text(
        38,
        571,
        "refrigerated meat, fish, milk, eggs, leftovers and cut fruit or vegetables.",
    )
    text(
        38,
        600,
        "Butter, hard cheeses such as cheddar, and whole uncut fruit can generally stay.",
    )
    panel(622, 64, "#FBF0EA")
    text(
        53,
        648,
        "Never taste food to check it. Touch and smell cannot prove it is safe.",
        14,
        bold,
        red,
    )
    text(
        53, 670, "If you cannot tell whether a perishable item stayed safe, throw it away."
    )
    for i, (publisher, label, url) in enumerate(sources):
        y = 717 + i * 20
        text(38, y, publisher, 11, bold, green)
        text(142, y, label + "  (online)", 11, "Helvetica", green)
        c.linkURL(url, (38, 792 - y - 3, 400, 792 - y + 12), relative=0, thickness=0)
    c.save()
    return path


if __name__ == "__main__":
    p = build_food_pdf()
    print("Wrote", p)
