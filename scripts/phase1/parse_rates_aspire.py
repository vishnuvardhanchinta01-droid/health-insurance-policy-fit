#!/usr/bin/env python3
"""Phase 1, step 3: rate-chart extractor for Niva Bupa Aspire (83 pages, largest of the four).

Aspire's chart is the most regular of the four once you see the pattern: 10
family types (1A, 1A1C, 1A2C, 1A3C, 1A4C, 2A, 2A1C, 2A2C, 2A3C, 2A4C) x 4
zones x 4 benefit tiers (Gold+, Diamond+, Platinum+, Titanium+), each tier a
full age-band x sum-insured grid. Zone definitions are in Annexure 1 on page
82 (4 zones here, not 3 like Care/ReAssure).

Two things from docs/phase1_plan.md's known risks confirmed on this chart:
- The rate chart also carries the Fast Forward add-on's UIN (NBHHLIA24126V012324).
  Only the base product UIN (NBHHLIP26049V022526, printed as "Product UIN:" on
  page 1) is used -- the add-on UIN is read and logged but never written into
  rates/niva_aspire.csv, per the UIN rule in CLAUDE.md.
- Every page's footer states premiums are "inclusive of First Step Towards
  Health Insurance Discount". This is disclosed but not quantified anywhere
  in the chart, so it's recorded as a note, not backed out as a number.

The age-band/sum-insured header is split across three lines ("Age_Band/",
then the 10 sum-insured values, then "Sum insured" on its own line) -- a
column label that wraps around its own data row in the text extraction.

Run from the project folder:  python scripts/phase1/parse_rates_aspire.py
Writes data/parsed/rates/niva_aspire.csv and data/parsed/rules/niva_aspire.json.
"""
import csv
import json
import logging
import random
import re
from pathlib import Path

for _n in ("pypdf", "fontTools"):
    logging.getLogger(_n).setLevel(logging.ERROR)
import pdfplumber

ROOT = Path(__file__).resolve().parent.parent.parent
PDF = ROOT / "data" / "raw" / "niva_aspire" / "rate_chart.pdf"
RATES_OUT = ROOT / "data" / "parsed" / "rates" / "niva_aspire.csv"
RULES_OUT = ROOT / "data" / "parsed" / "rules" / "niva_aspire.json"

PRODUCT_UIN_RE = re.compile(r"Product UIN:\s*([A-Z0-9]+)")
ADDON_UIN_RE = re.compile(r"Add-on UIN:\s*([A-Z0-9]+)")
FAMILY_RE = re.compile(r"^(?:Individual|Family Floater) - (\dA(?:\dC)?)$")
ZONE_RE = re.compile(r"^Zone ([1234])$")
TIER_RE = re.compile(r"^(Gold\+|Diamond\+|Platinum\+|Titanium\+)$")
AGE_BANDS_IN_ORDER = [
    "00-17", "18-25", "26-30", "31-35", "36-40", "41-45",
    "46-50", "51-55", "56-60", "61-65", "66-70", "71-75", "75+",
]
AGE_ROW_RE = re.compile(r"^(" + "|".join(re.escape(a) for a in AGE_BANDS_IN_ORDER) + r")\s+(.+)$")
TIER_ORDER = ["Gold+", "Diamond+", "Platinum+", "Titanium+"]
TIER_SLUG = {"Gold+": "gold_plus", "Diamond+": "diamond_plus", "Platinum+": "platinum_plus", "Titanium+": "titanium_plus"}


def parse_numbers(s):
    return [int(v.replace(",", "")) for v in s.split()]


def main():
    pages_text = []
    with pdfplumber.open(PDF) as pdf:
        for page in pdf.pages:
            pages_text.append(page.extract_text())

    product_uin = addon_uin = None
    for text in pages_text:
        if product_uin is None:
            m = PRODUCT_UIN_RE.search(text)
            if m:
                product_uin = m.group(1)
        if addon_uin is None:
            m = ADDON_UIN_RE.search(text)
            if m:
                addon_uin = m.group(1)
    assert product_uin, "could not find 'Product UIN:' anywhere in the Aspire rate chart"

    current_family = current_zone = current_tier = None
    sum_insured_cols = None
    si_state = None  # None -> "expect_values" -> "expect_label" -> None
    rows = {}  # (family, zone, tier, age_band, si) -> (premium, page_num)

    for page_num, text in enumerate(pages_text, start=1):
        for line in text.splitlines():
            line = line.strip()

            m = FAMILY_RE.match(line)
            if m:
                current_family = m.group(1)
                continue
            m = ZONE_RE.match(line)
            if m:
                current_zone = int(m.group(1))
                continue
            m = TIER_RE.match(line)
            if m:
                current_tier = m.group(1)
                continue

            if line == "Age_Band/":
                si_state = "expect_values"
                continue
            if si_state == "expect_values":
                sum_insured_cols = parse_numbers(line)
                si_state = "expect_label"
                continue
            if si_state == "expect_label":
                si_state = None  # the "Sum insured" label line itself, nothing to parse
                continue

            m = AGE_ROW_RE.match(line)
            if not (m and current_family and current_zone and current_tier and sum_insured_cols):
                continue
            age_band = m.group(1)
            values = parse_numbers(m.group(2))
            if len(values) != len(sum_insured_cols):
                print(
                    f"WARNING page {page_num}: {current_family}/zone{current_zone}/{current_tier} "
                    f"row {age_band!r} has {len(values)} values, expected {len(sum_insured_cols)} -- skipped"
                )
                continue
            for si, premium in zip(sum_insured_cols, values):
                key = (current_family, current_zone, current_tier, age_band, si)
                rows[key] = (premium, page_num)

    # ---- write the long-format rate CSV ----
    RATES_OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(RATES_OUT, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow([
            "policy_id", "uin", "plan_or_variant", "zone", "family_type",
            "age_band", "sum_insured", "premium", "tax_basis", "tenure_years",
            "source_page",
        ])
        for (family, zone, tier, age_band, si), (premium, page_num) in rows.items():
            w.writerow([
                "niva_aspire", product_uin, TIER_SLUG[tier], f"zone{zone}", family,
                age_band, si, premium, "exclusive", 1, page_num,
            ])

    # ---- rules JSON ----
    rules = {
        "policy_id": "niva_aspire",
        "uin": product_uin,
        "notes": [
            "The rate chart PDF also carries an add-on's UIN "
            f"({addon_uin}, 'Fast Forward'). Only the base product UIN ({product_uin}) is used "
            "in rates/niva_aspire.csv -- never mix the add-on UIN in, per the UIN rule in CLAUDE.md.",
            "Every page states premiums are 'inclusive of First Step Towards Health Insurance "
            "Discount' (new-business only). Disclosed but not quantified anywhere in the chart -- "
            "recorded here as a fact, not backed out as a number.",
            "00-17 is only priced for family type 1A (Individual), same pattern as ReAssure -- "
            "every Family Floater type starts at 18-25, no 00-17 row.",
            "4 zones here (not 3 like Care/ReAssure); see 'zones' below for Annexure 1 city lists.",
        ],
        "zones": {},
        "source": "data/raw/niva_aspire/rate_chart.pdf (83 pages: 1 intro, 80 rate pages, "
                   "1 zone-definitions annexure, 1 contact page)",
    }
    zone_text = pages_text[81]  # page 82, 0-indexed
    current_zone_num = None
    for line in zone_text.splitlines():
        line = line.strip()
        m = re.match(r"^Zone (\d) (.+)$", line)
        if m:
            current_zone_num = m.group(1)
            rules["zones"][f"zone{current_zone_num}"] = m.group(2)
        elif current_zone_num and line and not line.startswith("Annexure"):
            rules["zones"][f"zone{current_zone_num}"] += " " + line
    RULES_OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(RULES_OUT, "w") as f:
        json.dump(rules, f, indent=2)

    # ---- sanity checks ----
    families_found = sorted({k[0] for k in rows}, key=lambda f: (len(f), f))
    zones_found = sorted({k[1] for k in rows})
    tiers_found = [t for t in TIER_ORDER if t in {k[2] for k in rows}]
    print(f"Product UIN: {product_uin} | Add-on UIN seen but excluded: {addon_uin}")
    print(f"Family types found: {families_found}")
    print(f"Zones found: {zones_found}")
    print(f"Tiers found: {tiers_found}")
    print(f"Total unique cells: {len(rows)}")

    expected = 0
    for f in families_found:
        bands = AGE_BANDS_IN_ORDER if f == "1A" else [a for a in AGE_BANDS_IN_ORDER if a != "00-17"]
        expected += len(zones_found) * len(tiers_found) * len(bands) * 10
    print(f"Expected unique cells (00-17 only for 1A, 10 sum-insured points): {expected}")

    keys = list(rows.keys())
    print(f"Duplicate keys: {len(keys) - len(set(keys))}")

    by_group = {}
    for (f, z, t, a, s), (p, _pg) in rows.items():
        by_group.setdefault((f, z, t), {}).setdefault(a, {})[s] = p

    age_violations, si_violations = [], []
    for (f, z, t), by_age in by_group.items():
        for si in sorted({s for ages in by_age.values() for s in ages}):
            bands_present = [a for a in AGE_BANDS_IN_ORDER if si in by_age.get(a, {})]
            seq = [by_age[a][si] for a in bands_present]
            if seq != sorted(seq):
                age_violations.append((f, z, t, si))
        for a, by_si in by_age.items():
            items = sorted(by_si.items())
            vals = [v for _, v in items]
            if vals != sorted(vals):
                si_violations.append((f, z, t, a))
    print(f"Combos where premium does NOT rise with age band: {len(age_violations)}")
    if age_violations:
        print("  e.g.", age_violations[:5])
    print(f"Combos where premium does NOT rise with sum insured: {len(si_violations)}")
    if si_violations:
        print("  e.g.", si_violations[:5])

    # zone direction: find which ordering (ascending or descending zone number) is monotonic
    zone_asc_violations, zone_desc_violations = 0, 0
    by_fta = {}
    for (f, z, t, a, s), (p, _pg) in rows.items():
        by_fta.setdefault((f, t, a), {}).setdefault(s, {})[z] = p
    for (f, t, a), by_s in by_fta.items():
        for s, by_z in by_s.items():
            seq = [by_z[z] for z in zones_found if z in by_z]
            if seq != sorted(seq):
                zone_asc_violations += 1
            if seq != sorted(seq, reverse=True):
                zone_desc_violations += 1
    print(f"Zone-ordering check: ascending (zone1 cheapest) violations = {zone_asc_violations}, "
          f"descending (zone1 costliest) violations = {zone_desc_violations}")

    # tier direction: Gold+ < Diamond+ < Platinum+ < Titanium+ expected
    by_fza = {}
    for (f, z, t, a, s), (p, _pg) in rows.items():
        by_fza.setdefault((f, z, a), {}).setdefault(s, {})[t] = p
    tier_violations = 0
    for (f, z, a), by_s in by_fza.items():
        for s, by_t in by_s.items():
            seq = [by_t[t] for t in tiers_found if t in by_t]
            if seq != sorted(seq):
                tier_violations += 1
    print(f"Tier-ordering violations (expect Gold+ < Diamond+ < Platinum+ < Titanium+): {tier_violations}")

    # ---- 20 cells for the owner to spot-check by eye ----
    random.seed(42)
    sample_keys = random.sample(keys, min(20, len(keys)))
    sample_keys.sort(key=lambda k: (families_found.index(k[0]), k[1], TIER_ORDER.index(k[2]), AGE_BANDS_IN_ORDER.index(k[3])))
    print("\n20 sample cells to check against the PDF (family, zone, tier, age band, sum insured, premium, page):")
    for k in sample_keys:
        premium, page_num = rows[k]
        f, z, t, a, s = k
        print(f"  page {page_num}: {f}, zone{z}, {t}, {a}, SI Rs.{s:,} -> premium Rs.{premium:,}")

    print(f"\nWrote {len(rows)} rate rows to {RATES_OUT.relative_to(ROOT)}")
    print(f"Wrote rules to {RULES_OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
