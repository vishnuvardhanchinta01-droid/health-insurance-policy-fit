#!/usr/bin/env python3
"""Prepare the blind cell check: 10 random premium cells (2 Tata, 2 Care, 3 Reassure, 3 Aspire, seed 456), page images, task file.
The task file does NOT contain the premium. Expected values go to cellcheck_expected.json (the agent never reads it).
  .venv/bin/python scripts/cost/cell_check_prep.py            -> writes data/agent_io/phase456/cellcheck/
  .venv/bin/python scripts/cost/cell_check_prep.py --compare  -> reads cell_answers.json, prints x/10, writes eval/phase456/cell_check.csv"""
import csv
import json
import random
import sys
from pathlib import Path

import pdfplumber
import pypdfium2 as pdfium

ROOT = Path(__file__).resolve().parent.parent.parent
OUT = ROOT / "data/agent_io/phase456/cellcheck"
PLAN = [("tata_medicare_plus", 2), ("care_classic", 2), ("niva_reassure", 3), ("niva_aspire", 3)]
SCALE = 2.0


def care_crop(page_no_unused):
    pg = pdfplumber.open(ROOT / "data/raw/care_classic/rate_chart.pdf").pages[0]
    heads = {w["text"]: w["top"] for w in pg.extract_words() if w["x0"] < 70 and w["text"] in ("1A1C", "1A2C", "1A3C", "2A", "2A1C", "2A2C", "2A3C")}
    return heads, pg.height


def prep():
    OUT.mkdir(parents=True, exist_ok=True)
    rng = random.Random(456)
    cells, expected = [], {}
    heads, care_h = care_crop(1)
    for policy, k in PLAN:
        rows = list(csv.DictReader(open(ROOT / "data/parsed/rates" / f"{policy}.csv")))
        for row in rng.sample(rows, k):
            cid = f"cell_{len(cells) + 1:02d}"
            pdf = pdfium.PdfDocument(str(ROOT / "data/raw" / policy / "rate_chart.pdf"))
            page = pdf[int(row["source_page"]) - 1]
            w, h = page.get_size()
            crop = (0, 0, 0, 0)
            if policy == "care_classic":
                top = heads[row["family_type"]] - 15
                crop = (0, h - (top + 560), 0, top)     # (left, bottom, right, top) amounts removed
            img = page.render(scale=SCALE, crop=crop).to_pil()
            img.save(OUT / f"{cid}.png")
            cells.append({"cell_id": cid, "image": str(OUT / f"{cid}.png"), "policy": policy,
                          "plan_or_variant": row["plan_or_variant"], "zone": row["zone"], "family_type": row["family_type"],
                          "age_band": row["age_band"], "sum_insured": int(row["sum_insured"])})
            expected[cid] = {"premium": int(row["premium"]), "page": int(row["source_page"])}
    task = {"instructions": (
        "You read premium cells from images of insurance rate charts. Use ONLY the image files named in each item (open them with the Read tool). "
        "Do not open any other file, do not search the project, do not guess. For each item, find the table block for the given zone and family type "
        "(Care's 'zone3' means the base grid shown; Tata has one rate for all zones; Tata 'plan_or_variant' is the deductible block, e.g. deductible_2L = 'Deductible Amount 2 Lac'), "
        "the row for the age band, and the column for the sum insured (rupees; 1 lakh = 100000). Copy the number printed in that cell as an integer without commas. "
        "If you cannot find the cell, write null. Write a JSON list [{\"cell_id\":..., \"premium\": <int or null>, \"note\": \"\"}] to the output path given below."),
        "output_path": str(OUT / "cell_answers.json"), "cells": cells}
    json.dump(task, open(OUT / "cell_task.json", "w"), indent=1)
    json.dump(expected, open(OUT / "cellcheck_expected.json", "w"), indent=1)
    print("prepared", len(cells), "cells ->", OUT)


def compare():
    exp = json.load(open(OUT / "cellcheck_expected.json"))
    task = {c["cell_id"]: c for c in json.load(open(OUT / "cell_task.json"))["cells"]}
    ans = {a["cell_id"]: a for a in json.load(open(OUT / "cell_answers.json"))}
    ok = 0
    with open(ROOT / "eval/phase456/cell_check.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["cell_id", "policy", "variant", "zone", "family", "age_band", "sum_insured", "page", "csv_premium", "agent_read", "match", "note"])
        for cid, e in exp.items():
            c = task[cid]; a = ans.get(cid, {"premium": None, "note": "no answer"})
            m = a["premium"] == e["premium"]; ok += m
            w.writerow([cid, c["policy"], c["plan_or_variant"], c["zone"], c["family_type"], c["age_band"], c["sum_insured"], e["page"], e["premium"], a["premium"], m, a.get("note", "")])
    print(f"agent cell check: {ok}/{len(exp)} match")


if __name__ == "__main__":
    compare() if "--compare" in sys.argv else prep()
