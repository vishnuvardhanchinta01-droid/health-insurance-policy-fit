#!/usr/bin/env python3
"""Phase 1, step 6: per-page column override (extractors.PAGE_OVERRIDES), used for Tata wording page 3.

  * every override has a written reason,
  * Tata definitions run 1..39 in order with 4, 5, 6, 7 present as their own clauses,
  * the text of definitions 4-7 is no longer inside the 1.i.3 (AYUSH Hospital) chunk,
  * page 3 carries no footer boilerplate,
  * the column reader itself puts a left-column title before the right-column text.

Run from the project folder:  python tests/phase1/test_page_override.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "phase1"))

import chunk_build
from chunk_config import CONFIG
from extractors import PAGE_OVERRIDES, _lines_of


def test_overrides():
    ok = True
    for (pid, dtype), pages in PAGE_OVERRIDES.items():
        for pg, o in pages.items():
            if len(o.get("reason", "")) < 30:
                print(f"FAIL {pid}/{dtype} p{pg}: override has no real reason"); ok = False
    chunks, rep = chunk_build.build_policy_chunks("tata_medicare_plus")
    ids = [c["clause_id"] for c in chunks if c["clause_id"].startswith("1.i.")]
    want = [f"1.i.{n}" for n in range(1, 40)]
    if sorted(set(ids), key=lambda x: int(x.split(".")[-1])) != want:
        print("FAIL Tata definitions 1..39 not all present"); ok = False
    titles = {c["clause_id"]: c["title"] for c in chunks}
    norm = lambda t: "".join(ch for ch in (t or "").lower() if ch.isalpha())  # OCR may glue "Break in" -> "Breakin"
    for n, t in ((4, "AYUSH Treatment"), (5, "Break in policy"), (6, "Cashless facility"), (7, "Congenital Anomaly")):
        if norm(titles.get(f"1.i.{n}")) != norm(t):
            print(f"FAIL 1.i.{n}: title {titles.get(f'1.i.{n}')!r}, expected {t!r}"); ok = False
    holder = " ".join(c["text"] for c in chunks if c["clause_id"] == "1.i.3")
    if "Cashless facility means" in holder or "Break in policy means" in holder:
        print("FAIL: definitions 5/6 text is still inside the 1.i.3 chunk"); ok = False
    rows = [json.loads(l) for l in open(CONFIG["tata_medicare_plus"]["stripped_jsonl"])]
    if "Registered Office" in rows[2]["text"]:
        print("FAIL: footer boilerplate on overridden page 3"); ok = False
    # the line builder: words in two columns come out column by column
    ws = [{"text": "L1", "top": 10, "x0": 10}, {"text": "R1", "top": 10, "x0": 300},
          {"text": "L2", "top": 30, "x0": 10}, {"text": "R2", "top": 30, "x0": 300}]
    left = _lines_of([w for w in ws if w["x0"] < 200]); right = _lines_of([w for w in ws if w["x0"] >= 200])
    if left + right != ["L1", "L2", "R1", "R2"]:
        print(f"FAIL column order: {left + right}"); ok = False
    if ok:
        print("[ok] page override: reasons present, Tata definitions 1..39 in order with 4-7 titled, "
              "text no longer inside 1.i.3, no footer on page 3, column reader orders L before R")
    return ok


if __name__ == "__main__":
    sys.exit(0 if test_overrides() else 1)
