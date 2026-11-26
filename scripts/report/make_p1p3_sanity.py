#!/usr/bin/env python3
"""Owner check sheet for the new persona reports: 8 need lines and 8 parameter lines (waiting periods, co-payment, sub-limits)
taken from reports/P1__*.md and reports/P3__*.md. One need line and one parameter line per (persona, policy); the choice among the
lines of a report is random with a fixed seed (9). Columns your_verdict and your_note stay empty for the owner.
Output: eval/phase9/report_P1P3_sanity.csv.   .venv/bin/python scripts/report/make_p1p3_sanity.py"""
import csv
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(Path(__file__).parent))
import build_reports as br
from personas import POLICIES

FIELDS = {"Initial waiting": "initial_waiting_days", "Pre-existing disease waiting": "pre_existing_waiting_months",
          "Specific-disease waiting": "specific_disease_waiting_months", "Sub-limits": "sub_limits", "Co-payment triggers": "co_payment"}
rng = random.Random(9)
rows = []
for pid in ("P1", "P3"):
    for p in POLICIES:
        md = (br.REPORTS / f"{pid}__{p}.md").read_text()
        # need lines: "**a1. need** — _status_" followed by the answer line and its evidence bullets
        blocks = re.findall(r"\*\*([a-z]\d)\. (.+?)\*\* — _(.+?)_\n\n(.+?)\n((?:\n?- .+\n)*)", md)
        pick = rng.choice(blocks)
        rows.append(["need", p, pid, f"{pick[0]} {pick[1]} -> {pick[2]}: {pick[3]}", " | ".join(l[2:] for l in pick[4].strip().split("\n") if l.startswith("- "))[:600], "", ""])
for pid in ("P1", "P3"):
    for p in POLICIES:
        md = (br.REPORTS / f"{pid}__{p}.md").read_text()
        label = rng.choice(list(FIELDS))
        line = next(l for l in md.split("\n") if l.startswith(f"- **{label}:**"))
        P = br.load_params(p)["fields"][FIELDS[label]]["entries"]
        real = [e for e in P if e["status"] != "not_stated" and e.get("quote")]
        ev = f"{real[0]['chunk_id']} p{real[0].get('page')}: {br.norm(real[0]['quote'])[:300]}" if real else "none (the report says not stated)"
        rows.append(["parameter", p, pid, line[2:], ev, "", ""])
out = ROOT / "eval/phase9/report_P1P3_sanity.csv"
with open(out, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["item", "policy", "persona", "line", "evidence", "your_verdict", "your_note"])
    w.writerows(rows)
print("wrote", out, len(rows), "rows")
