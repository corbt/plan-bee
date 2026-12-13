# Household equipment & supplies (private fork)

Put your household's own emergency documentation in this folder inside your **private fork** (for example `you/plan-bee-private`). **Never commit personal information, home addresses, or inventory lists to a public repository.**

Anything you put here (`.pdf`, `.md`, `.txt`, `.html`) is automatically:

1. Indexed by `scripts/build_index.py` with boosted search priority so the offline AI assistant finds your exact equipment specs and supply totals before generic guides.
2. Surfaced in the **Household & equipment** shelf in the Library UI and on `START-HERE.html`.
3. Recognized by `harness/kit.py`, which tells the assistant to check `library/household/` whenever you ask about your own generator, power station, heater, camp stove, water filter, or emergency food/water supply.

## Recommended files to add

- **Equipment manuals (PDFs):**
  - Generator owner's manual (fuel consumption, oil weight, break-in, troubleshooting, wattage limits)
  - Portable power station manual (max AC/solar input, surge limits, UPS mode)
  - Indoor propane heater & hose/filter manuals
  - Camp stove and water filter manuals (especially freezing/maintenance rules)
  - GMRS/ham radio manual and local channel programming sheet
- **`Household-Inventory.md`:** A concise Markdown summary of what you actually have on hand so the assistant can calculate days of water, fuel, or calories with `library_calculate` and `library_nutrition_check`. Example structure:

```markdown
# Household Emergency Inventory

## Water & sanitation
- Stored potable water: 110 gallons (two 55-gallon drums + drum pump)
- Filtration & treatment: Sawyer Squeeze filter, unscented bleach, purification tablets
- Sanitation: twin-bucket setup (two 5-gal buckets, toilet seat lid, contractor bags, sawdust)

## Power, fuel & heat
- Generator: <Brand & Model> (dual-fuel, <rated> W propane / <rated> W gas)
- Fuel on hand: <N> x 20 lb propane tanks (stored outdoors)
- Power station: <Brand & Model> (<Wh> capacity, max <W> AC charge rate)
- Indoor heat: <Brand & Model> + battery CO detectors on every floor

## Food & nutrition
- Dry staples: rice, beans, oats, flour, powdered milk, oil, iodized salt, sugar
- Supplements: adult and children's multivitamins, oral rehydration salts (ORS)

## Medical & communications
- Medical: first aid kit, OTC meds (ibuprofen, acetaminophen, loperamide, antihistamines)
- Comms: NOAA weather radio, GMRS radios (agreed family channel), printed contacts
```

After adding or updating files here, rebuild the index:

```bash
python3 scripts/build_index.py
```
