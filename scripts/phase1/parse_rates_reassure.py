#!/usr/bin/env python3
"""Phase 1, step 3: rate-chart extractor for Niva Bupa ReAssure (original).

ReAssure's chart is the first one with a real zone axis as separate tables:
10 family types (1A, 1A1C, 1A2C, 1A3C, 1A4C, 2A, 2A1C, 2A2C, 2A3C, 2A4C), each
with 3 full zone sub-tables (13 age bands x 12 sum-insured points). Three
insurer-specific quirks found while reading the raw text, all confirmed by
checking word positions (not just text order) before trusting them:

1. Numbers are inconsistently split by a stray space after the leading digit
   due to font kerning, e.g. "15,041" prints as two text tokens "1" "5,041",
   and lakh-grouped values like "1,51,456" print as "1" ",51,456". Both are
   rejoined by parse_numbers() below.
2. On page 1, the Zone-1 table's first row (which should be age band 00-17)
   is labelled "Zone 1" instead -- the zone banner text appears to have
   overwritten the row label for just that one row. This only happens for
   family type 1A, where 00-17 is actually priced (every other family type
   shows "-" for 00-17, since the primary member can't be a lone minor once
   there are other adults/children on the policy). Treated as the 00-17 row.
3. The whole 1A4C block (3 zones, all cells) is printed twice in the PDF
   (pages 6-7, then again pages 7-8), byte-for-byte identical. Deduplicated
   by key -- re-occurrences with matching values are dropped silently and
   counted; a mismatched re-occurrence would raise, since that would mean
   the insurer's chart disagrees with itself.

Run from the project folder:  python scripts/phase1/parse_rates_reassure.py
Writes data/parsed/rates/niva_reassure.csv and data/parsed/rules/niva_reassure.json.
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
PDF = ROOT / "data" / "raw" / "niva_reassure" / "rate_chart.pdf"
RATES_OUT = ROOT / "data" / "parsed" / "rates" / "niva_reassure.csv"
RULES_OUT = ROOT / "data" / "parsed" / "rules" / "niva_reassure.json"

UIN_RE = re.compile(r"[A-Z]{6,8}\d{5}V\d{6}")
FAMILY_RE = re.compile(r"^\dA(\dC)?$")
ZONE_BARE_RE = re.compile(r"^Zone ([123])$")
ZONE_DATA_RE = re.compile(r"^Zone ([123])\s+(.+)$")
SI_HDR_RE = re.compile(r"^Age [Bb]and/\s*SI\s+(.+)$")
AGE_BANDS_IN_ORDER = [
    "00-17", "18-35", "36-40", "41-45", "46-50", "51-55", "56-59",
    "60", "61-65", "66-70", "71-75", "76-80", "80+",
]
AGE_ROW_RE = re.compile(r"^(" + "|".join(re.escape(a) for a in AGE_BANDS_IN_ORDER) + r")\s+(.+)$")


def parse_numbers(rest):
    """Tokenize a row's number cells, rejoining the font-kerning split
    (lone digit chunk, no comma, followed by a comma-bearing remainder)."""
    raw = rest.split()
    tokens = []
    i = 0
    while i < len(raw):
        t = raw[i]
        if t == "-":
            tokens.append(None)
            i += 1
            continue
        if re.fullmatch(r"\d{1,2}", t) and i + 1 < len(raw) and "," in raw[i + 1]:
            tokens.append(t + raw[i + 1])
            i += 2
            continue
        tokens.append(t)
        i += 1
    return [int(t.replace(",", "")) if t is not None else None for t in tokens]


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
    assert uin, "could not find a UIN anywhere in the ReAssure rate chart"

    sum_insured_cols = None
    current_family = None
    current_zone = None
    rows = {}  # (family, zone, age_band, si) -> (premium, source_page)
    duplicate_matches, duplicate_conflicts, mislabeled_00_17_fixed = 0, 0, 0

    for page_num, text in enumerate(pages_text, start=1):
        for line in text.splitlines():
            line = line.strip()

            if FAMILY_RE.match(line):
                current_family = line
                continue
            if ZONE_BARE_RE.match(line):
                current_zone = int(ZONE_BARE_RE.match(line).group(1))
                continue
            m = SI_HDR_RE.match(line)
            if m:
                sum_insured_cols = parse_numbers(m.group(1))
                continue

            m = ZONE_DATA_RE.match(line)
            if m and sum_insured_cols and len(parse_numbers(m.group(2))) == len(sum_insured_cols):
                # the mislabeled 00-17 row (see module docstring, point 2)
                age_band, values = "00-17", parse_numbers(m.group(2))
                mislabeled_00_17_fixed += 1
            else:
                m = AGE_ROW_RE.match(line)
                if not (m and current_family and current_zone and sum_insured_cols):
                    continue
                age_band, values = m.group(1), parse_numbers(m.group(2))

            if len(values) != len(sum_insured_cols):
                print(
                    f"WARNING page {page_num}: family {current_family} zone {current_zone} "
                    f"row {age_band!r} has {len(values)} values, expected {len(sum_insured_cols)} -- skipped"
                )
                continue

            for si, premium in zip(sum_insured_cols, values):
                if premium is None:
                    continue  # "-" cell: age band not applicable for this family type
                key = (current_family, current_zone, age_band, si)
                if key in rows:
                    if rows[key][0] == premium:
                        duplicate_matches += 1
                    else:
                        duplicate_conflicts += 1
                        print(f"CONFLICT {key}: {rows[key][0]} vs {premium}")
                    continue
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
        for (family, zone, age_band, si), (premium, page_num) in rows.items():
            w.writerow([
                "niva_reassure", uin, "base", f"zone{zone}", family,
                age_band, si, premium, "exclusive", 1, page_num,
            ])

    # ---- rules JSON ----
    rules = {
        "policy_id": "niva_reassure",
        "uin": uin,
        "notes": [
            "Base plan rates are exclusive of tax, 1-year policy tenure, per the disclaimer "
            "repeated on every rate-chart page.",
            "00-17 (minor, no adult) is only priced for family type 1A -- every other family "
            "type shows '-' for 00-17 because the primary member can't be a lone minor once "
            "other adults/children are on the policy.",
            "Zone-1 table's 00-17 row is printed with the row label 'Zone 1' instead of '00-17' "
            "on page 1 of the source PDF -- a labelling bug in the insurer's own document, fixed "
            "during extraction (see parse_rates_reassure.py docstring).",
            "The entire 1A4C block (3 zones) is printed twice, byte-for-byte identical, across "
            "pages 6-8 of the source PDF -- deduplicated during extraction.",
            "Age band '60' is consistently priced BELOW age band '56-59' (and still below '61-65') "
            "for every family type, zone and sum insured -- 270 out of 270 possible combinations. "
            "This is not a parsing error (checked word positions, data is clean); it reads as a "
            "deliberate, systematic pricing tier for the single age of 60, not a data error.",
            "Zone 1 is the most expensive zone and Zone 3 is the base/cheapest zone (same "
            "convention as Care Classic) -- premium falls Zone1 -> Zone2 -> Zone3, confirmed with "
            "0 violations across every family/age/sum-insured combination.",
        ],
        "extraction_counts": {
            "mislabeled_00_17_rows_fixed": mislabeled_00_17_fixed,
            "duplicate_rows_skipped_matching": duplicate_matches,
            "duplicate_rows_conflicting": duplicate_conflicts,
        },
        "source": "data/raw/niva_reassure/rate_chart.pdf (15 pages, 2 of them an exact duplicate)",
    }
    RULES_OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(RULES_OUT, "w") as f:
        json.dump(rules, f, indent=2)

    # ---- sanity checks ----
    families_found = sorted({k[0] for k in rows}, key=lambda f: (len(f), f))
    zones_found = sorted({k[1] for k in rows})
    print(f"UIN: {uin}")
    print(f"Family types found: {families_found}")
    print(f"Zones found: {zones_found}")
    print(f"Mislabeled 'Zone N' rows fixed into 00-17: {mislabeled_00_17_fixed}")
    print(f"Duplicate rows skipped (matching values): {duplicate_matches}")
    print(f"Duplicate rows CONFLICTING (different values): {duplicate_conflicts}")
    print(f"Total unique cells: {len(rows)}")

    expected = 0
    for f in families_found:
        for z in zones_found:
            bands = AGE_BANDS_IN_ORDER if f == "1A" else [a for a in AGE_BANDS_IN_ORDER if a != "00-17"]
            expected += len(bands) * len(set(k[3] for k in rows))
    print(f"Expected unique cells given 00-17 pricing only for 1A: {expected}")

    keys = list(rows.keys())
    dupes = len(keys) - len(set(keys))
    print(f"Duplicate (family, zone, age_band, sum_insured) keys in final table: {dupes}")

    by_group = {}
    for (f, z, a, s), (p, _pg) in rows.items():
        by_group.setdefault((f, z), {}).setdefault(a, {})[s] = p

    age_violations = []
    for (f, z), by_age in by_group.items():
        for si in sorted({s for ages in by_age.values() for s in ages}):
            bands_present = [a for a in AGE_BANDS_IN_ORDER if si in by_age.get(a, {})]
            seq = [by_age[a][si] for a in bands_present]
            if seq != sorted(seq):
                age_violations.append((f, z, si))
    print(f"(family, zone, sum_insured) combos where premium does NOT rise with age band: {len(age_violations)}")
    if age_violations:
        print("  e.g.", age_violations[:5])

    si_violations = []
    for (f, z), by_age in by_group.items():
        for a, by_si in by_age.items():
            items = sorted(by_si.items())
            vals = [v for _, v in items]
            if vals != sorted(vals):
                si_violations.append((f, z, a))
    print(f"(family, zone, age_band) combos where premium does NOT rise with sum insured: {len(si_violations)}")
    if si_violations:
        print("  e.g.", si_violations[:5])

    # Zone 1 is the costliest zone (metros) and Zone 3 is the base/cheapest zone --
    # same convention as Care Classic's zonal loading table (Zone 1 +35%, Zone 3 base).
    zone_violations = []
    for f in families_found:
        for a in AGE_BANDS_IN_ORDER:
            for si in sorted({s for z in zones_found for s in by_group.get((f, z), {}).get(a, {})}):
                seq = [by_group[(f, z)][a][si] for z in zones_found if si in by_group.get((f, z), {}).get(a, {})]
                if seq != sorted(seq, reverse=True):
                    zone_violations.append((f, a, si))
    print(f"(family, age_band, sum_insured) combos where premium does NOT fall Zone1->Zone2->Zone3: {len(zone_violations)}")
    if zone_violations:
        print("  e.g.", zone_violations[:5])

    # ---- 20 cells for the owner to spot-check by eye ----
    random.seed(42)
    sample_keys = random.sample(keys, min(20, len(keys)))
    sample_keys.sort(key=lambda k: (families_found.index(k[0]), k[1], AGE_BANDS_IN_ORDER.index(k[2])))
    print("\n20 sample cells to check against the PDF (family, zone, age band, sum insured, premium, page):")
    for k in sample_keys:
        premium, page_num = rows[k]
        f, z, a, s = k
        print(f"  page {page_num}: {f}, zone{z}, {a}, SI Rs.{s:,} -> premium Rs.{premium:,}")

    print(f"\nWrote {len(rows)} rate rows to {RATES_OUT.relative_to(ROOT)}")
    print(f"Wrote rules to {RULES_OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
