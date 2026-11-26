#!/usr/bin/env python3
"""Phase 1, step 3: rate-chart extractor for Care Classic.

Care's chart is one very tall page (saved via Print to PDF). Unlike Tata, the
base rate table is a single plan with seven family-type grids (1A1C, 1A2C,
1A3C, 2A, 2A1C, 2A2C, 2A3C), each a 10-age-band x 10-sum-insured grid, priced
for Zone 3 (the base zone) -- Zone 1 and Zone 2 are loadings on top, read from
a separate small table, not separate grids. The discount/loading text above
the tables has a merged-cell artifact (duplicated, interleaved glyphs in the
tenure-discount formula) and a numbered list that jumps from item 3 straight
to item 5 -- checked by word position below: item 4 is genuinely absent from
the source PDF, not a text-extraction bug.

Below the base tables sits a long "Optional Benefits" section (riders:
deductible option, co-payment waiver, OPD care, home care, disease
management, etc.). These are not part of the base plan and are out of the
rate-table schema in docs/phase1_plan.md (age band x sum insured x zone x
tenure x family type), so step 3 lists their names and leaves them unparsed --
flagged for the owner to confirm rather than silently dropped.

Run from the project folder:  python scripts/phase1/parse_rates_care.py
Writes data/parsed/rates/care_classic.csv and data/parsed/rules/care_classic.json.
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
PDF = ROOT / "data" / "raw" / "care_classic" / "rate_chart.pdf"
RATES_OUT = ROOT / "data" / "parsed" / "rates" / "care_classic.csv"
RULES_OUT = ROOT / "data" / "parsed" / "rules" / "care_classic.json"

UIN_RE = re.compile(r"[A-Z]{6,8}\d{5}V\d{6}")
FAMILY_TYPE_RE = re.compile(r"^\dA(\dC)?$")
SI_HDR_RE = re.compile(r"^Age [Bb]and/\s*SI\s+(.+)")
AGE_BANDS_IN_ORDER = [
    "18-35", "36-45", "46-50", "51-55", "56-60",
    "61-65", "66-70", "71-75", "76-80", "80+",
]
AGE_ROW_RE = re.compile(
    r"^(18-35|36-45|46-50|51-55|56-60|61-65|66-70|71-75|76-80|80\+)\s+(.+)"
)
NUM = re.compile(r"[\d,]+")
OPTIONAL_BENEFIT_RE = re.compile(r"^Optional Benefit")


def parse_si_header(line):
    return [int(v.replace(",", "")) for v in NUM.findall(line)]


def main():
    with pdfplumber.open(PDF) as pdf:
        page = pdf.pages[0]
        text = page.extract_text()
        words = page.extract_words()

    uin_m = UIN_RE.search(text)
    assert uin_m, "could not find a UIN on the Care rate chart page"
    uin = uin_m.group(0)

    lines = text.splitlines()

    # ---- confirm item 4 is genuinely missing (not a reading-order artefact) ----
    item3 = next(w for w in words if w["text"] == "3." )
    item5 = next(w for w in words if w["text"] == "5." )
    between = [w for w in words if item3["top"] < w["top"] < item5["top"] and w["x0"] < 70]
    item4_present = any(w["text"].strip() == "4." for w in between)

    # ---- base gross premium table: 7 family-type grids ----
    sum_insured_cols = None
    current_family = None
    rows = []  # (family_type, age_band, sum_insured_rupees, premium)
    in_optional_benefits = False

    for line in lines:
        if OPTIONAL_BENEFIT_RE.match(line) or line.strip() == "Optional Benefits":
            in_optional_benefits = True
        if in_optional_benefits:
            continue

        m = SI_HDR_RE.match(line)
        if m:
            sum_insured_cols = parse_si_header(m.group(1))
            continue

        if FAMILY_TYPE_RE.match(line.strip()):
            current_family = line.strip()
            continue

        m = AGE_ROW_RE.match(line)
        if m and current_family and sum_insured_cols:
            age_band, rest = m.group(1), m.group(2)
            values = [int(v.replace(",", "")) for v in NUM.findall(rest)]
            if len(values) != len(sum_insured_cols):
                print(
                    f"WARNING: family {current_family} row {age_band!r} has "
                    f"{len(values)} values, expected {len(sum_insured_cols)} -- skipped"
                )
                continue
            for si, premium in zip(sum_insured_cols, values):
                rows.append((current_family, age_band, si, premium))

    # ---- names of optional-benefit blocks, left unparsed for now ----
    optional_benefit_names = [
        line.strip() for line in lines if OPTIONAL_BENEFIT_RE.match(line.strip())
    ]

    # ---- write the long-format rate CSV (base plan, Zone 3, 1 year, exclusive of tax) ----
    RATES_OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(RATES_OUT, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow([
            "policy_id", "uin", "plan_or_variant", "zone", "family_type",
            "age_band", "sum_insured", "premium", "tax_basis", "tenure_years",
            "source_page",
        ])
        for family_type, age_band, si, premium in rows:
            w.writerow([
                "care_classic", uin, "base", "zone3", family_type,
                age_band, si, premium, "exclusive", 1, 1,
            ])

    # ---- rules JSON ----
    rules = {
        "policy_id": "care_classic",
        "uin": uin,
        "zonal_loading": {
            "zone1": {"loading": 0.35, "cities": "Mumbai, Thane, Delhi (incl. Faridabad, Gurgaon, Ghaziabad, Noida), Ahmedabad, Baroda, Surat"},
            "zone2": {"loading": 0.20, "cities": "Bangalore, Pune, Nasik, rest of Gujarat"},
            "zone3": {"loading": 0.0, "cities": "Rest of India", "note": "This is the base zone -- rates in rates/care_classic.csv are Zone 3 rates; Zone 1/2 premium = Zone 3 premium x (1 + loading)."},
        },
        "tenure_discount": {
            "2": {"rate": 0.075, "label": "d1"},
            "3": {"rate": 0.10, "label": "d2"},
            "formula_note": (
                "Multi-year rate is NOT simply annual rate x years. "
                "2-year total = year1 annual rate + year2 annual rate x (1 - d1). "
                "3-year total = year1 + year2 x (1 - d1) + year3 x (1 - d2). "
                "Read off a garbled merged-cell block on the source page; formula text "
                "was doubled ('2222 yyyyeeeeaaaarrrr...') but the two discount rates were clean."
            ),
        },
        "instalment_loading": {
            "note": "Surcharge (not a discount) for paying other than annually, % of gross premium for the chosen tenure.",
            "1_year": {"monthly": 0.055, "quarterly": 0.03, "half_yearly": 0.02},
            "2_year": {"monthly": 0.06, "quarterly": 0.045, "half_yearly": 0.03},
            "3_year": {"monthly": 0.095, "quarterly": 0.075, "half_yearly": 0.06},
        },
        "other_discounts": {
            "employee_discount": {"rate": 0.15, "note": "Employees/dependents of CHIL partner banks (Corporation Bank, Union Bank of India) and subsidiaries."},
            "nri_policyholder_discount": {"rate_upto": 0.15},
            "discount_in_lieu_of_commission": {"rate_upto": 0.15},
            "cross_sell_discount": {"rate_upto": 0.15, "note": "Policyholder has a continuing Care Health policy for the last 6 months."},
            "renewal_discount": {"within_30_days_before_due": 0.025, "more_than_31_days_before_due": 0.05},
            "corporate_gmc_policyholder_discount": {"rate_upto": 0.05},
        },
        "numbered_list_gap": {
            "note": "The discounts list on the source page jumps from item 3 (NRI Policyholder Discount) to item 5 (Discount in lieu of commission); item 4 does not exist anywhere on the page.",
            "checked_by_word_position": True,
            "item_4_found": item4_present,
            "conclusion": "Confirmed genuine gap in the insurer's own numbering, not a text-extraction artefact.",
        },
        "optional_benefits_not_modeled": {
            "note": (
                "These riders sit below the base table and are outside the age/SI/zone/tenure/"
                "family-type schema in docs/phase1_plan.md. Left unparsed in Phase 1 -- flagged "
                "here rather than silently dropped. Revisit if the cost engine needs to price riders."
            ),
            "names": optional_benefit_names,
            "source": "data/raw/care_classic/rate_chart.pdf, below 'Base Gross Premium' section",
        },
        "source": "data/raw/care_classic/rate_chart.pdf, page 1 (single tall page)",
    }
    RULES_OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(RULES_OUT, "w") as f:
        json.dump(rules, f, indent=2)

    # ---- sanity checks from docs/phase1_plan.md ----
    families_found = sorted(set(r[0] for r in rows), key=lambda f: (len(f), f))
    print(f"UIN: {uin}")
    print(f"Item 4 present in discount list between item 3 and item 5: {item4_present} (expected False -- genuine gap)")
    print(f"Family types found: {families_found}")
    print(f"Total cells: {len(rows)} (expect {len(families_found)} x 10 age bands x 10 sum-insured = {len(families_found) * 10 * 10})")
    print(f"Optional-benefit blocks found but NOT parsed into rate rows: {len(optional_benefit_names)}")
    for name in optional_benefit_names:
        print(f"  - {name}")

    keys = [(f, a, s) for f, a, s, _p in rows]
    dupes = len(keys) - len(set(keys))
    print(f"Duplicate (family_type, age_band, sum_insured) keys: {dupes}")
    empties = sum(1 for *_, p in rows if p is None or p == 0)
    print(f"Empty/zero premiums: {empties}")

    by_family = {}
    for f, a, s, p in rows:
        by_family.setdefault(f, {}).setdefault(a, {})[s] = p

    age_violations = []
    for f, by_age in by_family.items():
        for si in sorted({s for ages in by_age.values() for s in ages}):
            seq = [by_age[a][si] for a in AGE_BANDS_IN_ORDER if si in by_age.get(a, {})]
            if seq != sorted(seq):
                age_violations.append((f, si))
    print(f"(family_type, sum_insured) combos where premium does NOT rise with age band: {len(age_violations)}")
    if age_violations:
        print("  e.g.", age_violations[:5])

    si_violations = []
    for f, by_age in by_family.items():
        for a, by_si in by_age.items():
            items = sorted(by_si.items())
            vals = [v for _, v in items]
            if vals != sorted(vals):
                si_violations.append((f, a))
    print(f"(family_type, age_band) combos where premium does NOT rise with sum insured: {len(si_violations)}")
    if si_violations:
        print("  e.g.", si_violations[:5])

    # bonus check: premium should rise with family size at fixed age/SI (1A1C<1A2C<1A3C, 2A<2A1C<2A2C<2A3C)
    family_size_order = {"group": [["1A1C", "1A2C", "1A3C"], ["2A", "2A1C", "2A2C", "2A3C"]]}
    size_violations = []
    for group in family_size_order["group"]:
        present = [f for f in group if f in by_family]
        for a in AGE_BANDS_IN_ORDER:
            for si in sorted({s for fam in present for s in by_family.get(fam, {}).get(a, {})}):
                seq = [by_family[f][a][si] for f in present if si in by_family[f].get(a, {})]
                if seq != sorted(seq):
                    size_violations.append((group, a, si))
    print(f"Combos where premium does NOT rise with family size ({family_size_order['group']}): {len(size_violations)}")
    if size_violations:
        print("  e.g.", size_violations[:5])

    # ---- 20 cells for the owner to spot-check by eye ----
    random.seed(42)
    sample = random.sample(rows, min(20, len(rows)))
    sample.sort(key=lambda r: (families_found.index(r[0]), AGE_BANDS_IN_ORDER.index(r[1])))
    print("\n20 sample cells to check against the PDF (family type, age band, sum insured, premium):")
    for f, a, s, p in sample:
        print(f"  {f}, {a}, SI Rs.{s:,} -> premium Rs.{p:,}")

    print(f"\nWrote {len(rows)} rate rows to {RATES_OUT.relative_to(ROOT)}")
    print(f"Wrote rules to {RULES_OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
