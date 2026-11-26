#!/usr/bin/env python3
"""Turns the corrections saved on the Review tab into regression-test rows: eval/phase7/new_test_cases.csv (question, policy, corrected answer, source).
Only rows whose verdict is "correction" become tests; "this is right" notes are kept in review_corrections.jsonl but add no test (nothing to fix).
Rows already in the csv are not added twice.   .venv/bin/python scripts/app/corrections_to_tests.py
"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SRC, OUT = ROOT / "eval/phase7/review_corrections.jsonl", ROOT / "eval/phase7/new_test_cases.csv"
COLS = ["question", "policy", "corrected_answer", "source"]


def convert():
    if not SRC.exists():
        print("no corrections saved yet")
        return 0
    have = {(r["question"], r["corrected_answer"]) for r in csv.DictReader(open(OUT, encoding="utf-8"))} if OUT.exists() else set()
    new = []
    for line in open(SRC, encoding="utf-8"):
        c = json.loads(line)
        if c["kind"] != "correction":
            continue
        row = dict(question=c["question"], policy=c.get("policy") or "all", corrected_answer=c["text"], source=f"review queue row {c['queue_row']} ({c['reason']})")
        if (row["question"], row["corrected_answer"]) not in have:
            new.append(row)
            have.add((row["question"], row["corrected_answer"]))
    write_header = not OUT.exists()
    with open(OUT, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        if write_header:
            w.writeheader()
        w.writerows(new)
    print(f"{len(new)} new test rows -> {OUT}")
    return len(new)


if __name__ == "__main__":
    convert()
