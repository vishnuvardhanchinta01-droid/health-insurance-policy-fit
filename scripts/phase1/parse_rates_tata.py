#!/usr/bin/env python3
"""Phase 1, step 3: rate-chart extractor for Tata AIG Medicare Plus.

Tata's rate chart is the smallest and simplest of the four: one pricing axis
(deductible amount) stacked above repeated age-band x sum-insured grids, all
for the individual (per-person) plan. The deductible label sits above its
table, not in it, and the Deductible-3-Lac and Deductible-15-Lac tables are
split across a page break -- both have to be carried forward by hand while
reading.

Run from the project folder:  python scripts/phase1/parse_rates_tata.py
Writes data/parsed/rates/tata_medicare_plus.csv and
data/parsed/rules/tata_medicare_plus.json. Prints the sanity-check report and
20 sample cells for the owner to check by eye against the PDF.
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
PDF = ROOT / "data" / "raw" / "tata_medicare_plus" / "rate_chart.pdf"
RATES_OUT = ROOT / "data" / "parsed" / "rates" / "tata_medicare_plus.csv"
RULES_OUT = ROOT / "data" / "parsed" / "rules" / "tata_medicare_plus.json"

UIN_RE = re.compile(r"[A-Z]{6,8}\d{5}V\d{6}")
DEDUCTIBLE_HDR = re.compile(r"Deductible Amount \(Rs\.\):\s*([\d.]+)\s*Lac")
SI_HDR = re.compile(r"Age Band/Sum Insured \(Rs\.\)\s*(.+)")
AGE_BAND_ROW = re.compile(
    r"^(91days-18yrs|19-35yrs|36-45yrs|46-50yrs|51-55yrs|56-60yrs|61-65yrs|66-70yrs|71\+yrs)\s+(.+)"
)
AGE_BANDS_IN_ORDER = [
    "91days-18yrs", "19-35yrs", "36-45yrs", "46-50yrs", "51-55yrs",
    "56-60yrs", "61-65yrs", "66-70yrs", "71+yrs",
]
NUM = re.compile(r"[\d,]+")


def to_rupees(token):
    """'3 Lac' -> 300000, '1 Crore' -> 10000000."""
    amount, unit = token.rsplit(" ", 1)
    amount = float(amount)
    if unit == "Lac":
        return int(amount * 100_000)
    if unit == "Crore":
        return int(amount * 1_00_00_000)
    raise ValueError(f"unknown unit in {token!r}")


def parse_sum_insured_header(line):
    """'3 Lac 5 Lac 10 Lac 15 Lac 20 Lac 25 Lac 50 Lac 1 Crore' -> list of rupee amounts."""
    tokens = line.split()
    amounts = []
    i = 0
    while i < len(tokens):
        amounts.append(to_rupees(f"{tokens[i]} {tokens[i + 1]}"))
        i += 2
    return amounts


def main():
    pages_text = []
    with pdfplumber.open(PDF) as pdf:
        for page in pdf.pages:
            pages_text.append(page.extract_text())

    uin = None
    for text in pages_text:
        m = UIN_RE.search(text)
        if m:
            uin = m.group(0)
            break
    assert uin, "could not find a UIN on any page of the Tata rate chart"

    sum_insured_cols = None  # carried across pages/tables; header repeats for every deductible table
    current_deductible = None
    rows = []  # (deductible_lac, age_band, sum_insured_rupees, premium, source_page)

    for page_num, text in enumerate(pages_text, start=1):
        for line in text.splitlines():
            m = DEDUCTIBLE_HDR.search(line)
            if m:
                current_deductible = float(m.group(1))
                continue
            m = SI_HDR.search(line)
            if m:
                sum_insured_cols = parse_sum_insured_header(m.group(1))
                continue
            m = AGE_BAND_ROW.match(line)
            if m:
                age_band, rest = m.group(1), m.group(2)
                values = [int(v.replace(",", "")) for v in NUM.findall(rest)]
                if current_deductible is None or sum_insured_cols is None:
                    continue  # illustration tables reuse "Age (years)"-style rows, not age bands
                if len(values) != len(sum_insured_cols):
                    print(
                        f"WARNING page {page_num}: row {age_band!r} under deductible "
                        f"{current_deductible} Lac has {len(values)} values, expected "
                        f"{len(sum_insured_cols)} -- skipped"
                    )
                    continue
                for si, premium in zip(sum_insured_cols, values):
                    rows.append((current_deductible, age_band, si, premium, page_num))

    # ---- write the long-format rate CSV ----
    RATES_OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(RATES_OUT, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow([
            "policy_id", "uin", "plan_or_variant", "zone", "family_type",
            "age_band", "sum_insured", "premium", "tax_basis", "tenure_years",
            "source_page",
        ])
        for deductible_lac, age_band, si, premium, page_num in rows:
            variant = f"deductible_{deductible_lac:g}L"
            w.writerow([
                "tata_medicare_plus", uin, variant, "all", "1A",
                age_band, si, premium, "exclusive", 1, page_num,
            ])

    # ---- rules JSON: discounts and loadings, read by hand off page 1 ----
    rules = {
        "policy_id": "tata_medicare_plus",
        "uin": uin,
        "tenure_discount": {"2": 0.05, "3": 0.10},
        "family_floater_discount": {"2": 0.20, "3": 0.28, ">3": 0.32},
        "employee_group_affinity_discount": 0.10,
        "global_cover_loading": 0.10,
        "risk_loading_notes": (
            "Insurer may apply a risk loading based on health declarations; "
            "max 100% per diagnosis/medical condition, max 150% overall per person. "
            "Not a fixed rate -- cannot be looked up, only flagged."
        ),
        "notes": [
            "Deductible amount (2/3/5/10/15/20 Lac) is a separate product variant, "
            "priced as its own full age-band x sum-insured grid, not a loading on a base rate.",
            "Rates in rates/tata_medicare_plus.csv are per-person (individual), annual, "
            "exclusive of tax. Floater premium = sum of per-person premiums, then apply "
            "family_floater_discount; tenure discount and global cover loading apply on top, "
            "per the worked illustrations on rate_chart.pdf pages 3-4.",
        ],
        "source": "data/raw/tata_medicare_plus/rate_chart.pdf, page 1 (discounts/loadings text)",
    }
    RULES_OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(RULES_OUT, "w") as f:
        json.dump(rules, f, indent=2)

    # ---- sanity checks from docs/phase1_plan.md ----
    deductibles = sorted(set(r[0] for r in rows))
    print(f"UIN: {uin}")
    print(f"Deductible tables found: {deductibles} Lac")
    print(f"Total cells: {len(rows)} (expect {len(deductibles)} x 9 age bands x 8 sum-insured = {len(deductibles) * 9 * 8})")

    keys = [(d, a, s) for d, a, s, *_ in rows]
    dupes = len(keys) - len(set(keys))
    print(f"Duplicate (deductible, age_band, sum_insured) keys: {dupes}")
    empties = sum(1 for *_, premium, _pg in rows if premium is None or premium == 0)
    print(f"Empty/zero premiums: {empties}")

    by_table = {}
    for d, a, s, p, _pg in rows:
        by_table.setdefault(d, {}).setdefault(a, {})[s] = p

    age_order_violations = []
    for d, by_age in by_table.items():
        for si in sorted({s for ages in by_age.values() for s in ages}):
            seq = [by_age[a][si] for a in AGE_BANDS_IN_ORDER if si in by_age.get(a, {})]
            if seq != sorted(seq):
                age_order_violations.append((d, si))
    print(f"Deductible/sum-insured combos where premium does NOT rise with age band: {len(age_order_violations)}")
    if age_order_violations:
        print("  e.g.", age_order_violations[:5])

    si_order_violations = []
    for d, by_age in by_table.items():
        for a, by_si in by_age.items():
            items = sorted(by_si.items())
            vals = [v for _, v in items]
            if vals != sorted(vals):
                si_order_violations.append((d, a))
    print(f"Deductible/age-band combos where premium does NOT rise with sum insured: {len(si_order_violations)}")
    if si_order_violations:
        print("  e.g.", si_order_violations[:5])

    # ---- 20 cells for the owner to spot-check by eye ----
    random.seed(42)
    sample = random.sample(rows, min(20, len(rows)))
    sample.sort(key=lambda r: (r[4], r[0], AGE_BANDS_IN_ORDER.index(r[1])))
    print("\n20 sample cells to check against the PDF (page, deductible Lac, age band, sum insured, premium):")
    for d, a, s, p, pg in sample:
        print(f"  page {pg}: deductible {d:g}L, {a}, SI Rs.{s:,} -> premium Rs.{p:,}")

    print(f"\nWrote {len(rows)} rate rows to {RATES_OUT.relative_to(ROOT)}")
    print(f"Wrote rules to {RULES_OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
