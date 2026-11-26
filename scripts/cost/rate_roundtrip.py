#!/usr/bin/env python3
"""Round-trip check of the parsed rate tables against the rate-chart PDF text (no LLM).

For every policy: read the PDF page text with pdfplumber (the pinned extraction stack), take each text line that starts
with an age-band label, and read the premiums on it. Then compare, per page:
  forward : every CSV row (page, variant, zone, family, age band), premiums in sum-insured order, appears as a text line
  reverse : every age-band text line with numbers is matched by CSV rows (no table row in the PDF is missing from the CSV)
This proves value and column order inside each row. It does not prove which zone/family block a row belongs to; the
agent cell check (10 random cells against page images) covers that.

  .venv/bin/python scripts/cost/rate_roundtrip.py   -> prints per-policy counts, writes eval/phase456/rate_roundtrip.json"""
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import pdfplumber

ROOT = Path(__file__).resolve().parent.parent.parent
POLICIES = ("tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire")
BAND = re.compile(r"^(\d{2}-\d{2}|91days-18yrs|\d{2}-\d{2}yrs|\d{2}\+(yrs)?|\d{2})$")
NUM = re.compile(r"^\d{1,3}(,\d{2,3})*$|^\d+$")


def norm_band(label):
    return re.sub(r"yrs$", "", label)


def merge_split_digits(tok):
    """pdfplumber sometimes splits '10,096' into '1' '0,096' (Reassure). Re-join a lone digit with the token after it."""
    out, i = [], 0
    while i < len(tok):
        if re.fullmatch(r"\d", tok[i]) and i + 1 < len(tok) and re.match(r"[\d,]", tok[i + 1]):
            out.append(tok[i] + tok[i + 1]); i += 2
        else:
            out.append(tok[i]); i += 1
    return out


def line_rows(page, policy):
    """[(band_label, premium tuple)] for every text line that starts with an age-band label followed by numbers/dashes."""
    rows = []
    for line in (page.extract_text() or "").split("\n"):
        tok = line.split()
        if policy == "niva_reassure" and len(tok) > 2 and tok[0] == "Zone" and tok[1].isdigit():
            tok = ["00-17"] + tok[2:]    # the insurer prints the 00-17 row of each Zone block with the label 'Zone n' (see rules/niva_reassure.json)
        if len(tok) < 3 or not BAND.match(tok[0]):
            continue
        rest = merge_split_digits(tok[1:])
        if not all(t == "-" or NUM.match(t) for t in rest):
            continue
        vals = tuple(int(t.replace(",", "")) for t in rest if t != "-")
        if vals:
            rows.append((norm_band(tok[0]), vals))
    return rows


def main():
    result = {}
    for p in POLICIES:
        pdf = pdfplumber.open(ROOT / "data/raw" / p / "rate_chart.pdf")
        text_rows = defaultdict(Counter)    # page -> Counter of (band, premiums in column order)
        for i, page in enumerate(pdf.pages, 1):
            for r in line_rows(page, p):
                text_rows[i][r] += 1
        groups = defaultdict(list)
        for row in csv.DictReader(open(ROOT / "data/parsed/rates" / f"{p}.csv")):
            k = (int(row["source_page"]), row["plan_or_variant"], row["zone"], row["family_type"], norm_band(row["age_band"]))
            groups[k].append((int(row["sum_insured"]), int(row["premium"])))
        cells = sum(len(v) for v in groups.values())
        csv_rows = defaultdict(Counter)
        fwd_ok = fwd_bad = 0; fwd_ex = []
        for (page, var, zone, fam, band), v in groups.items():
            key = (band, tuple(pr for _, pr in sorted(v)))
            csv_rows[page][key] += 1
            if key in text_rows[page]:
                fwd_ok += len(v)
            else:
                fwd_bad += len(v)
                if len(fwd_ex) < 5:
                    fwd_ex.append([page, var, zone, fam, band, list(key[1])[:4]])
        anywhere = {key for c in csv_rows.values() for key in c}
        rev_total = rev_missing = rev_dup = 0; rev_ex = []
        for page, c in text_rows.items():
            for key in c:
                rev_total += 1
                if key in csv_rows[page]:
                    continue
                if key in anywhere:
                    rev_dup += 1     # the same row is in the CSV from another page (the insurer prints some blocks twice)
                    continue
                rev_missing += 1
                if len(rev_ex) < 25:
                    rev_ex.append([page, key[0], list(key[1])[:4]])
        result[p] = {"csv_cells": cells, "forward_cells_found_in_text": fwd_ok, "forward_cells_not_found": fwd_bad,
                     "text_rows": rev_total, "text_rows_duplicate_of_other_page": rev_dup, "text_rows_not_in_csv": rev_missing,
                     "forward_examples": fwd_ex, "reverse_examples": rev_ex}
        print(f"{p}: CSV cells {cells}; found in PDF text {fwd_ok}; not found {fwd_bad}; PDF text rows {rev_total}, duplicates of another page {rev_dup}, not in CSV {rev_missing}")
    json.dump(result, open(ROOT / "eval/phase456/rate_roundtrip.json", "w"), indent=1)


if __name__ == "__main__":
    main()
