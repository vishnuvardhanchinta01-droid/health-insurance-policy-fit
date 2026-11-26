#!/usr/bin/env python3
"""Phase 1, step 8: eval/gold_ceiling.csv stays true. Every gold row's quote must still occur inside its gold
chunk, the file covers 10 distinct non-abstention questions, no question comes from the ABHI-only list, and rows
without a chunk say why. Run from the project folder:  .venv/bin/python tests/phase1/test_gold_ceiling.py
"""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def test_gold():
    rows = list(csv.DictReader(open(ROOT / "eval" / "gold_ceiling.csv")))
    chunks = {}
    for pid in {r["policy_id"] for r in rows}:
        for l in open(ROOT / "data" / "parsed" / "chunks" / f"{pid}.jsonl"):
            c = json.loads(l)
            chunks[c["chunk_id"]] = c
    ok = True
    qids = {int(r["qid"]) for r in rows}
    if len(qids) != 10 or qids & {2, 4, 12, 15, 16, 17, 18}:
        print(f"FAIL questions: {sorted(qids)} (want 10, no ABHI-only, no abstention)"); ok = False
    for r in rows:
        if r["gold_chunk_id"]:
            c = chunks.get(r["gold_chunk_id"])
            if c is None:
                print(f"FAIL Q{r['qid']}: chunk {r['gold_chunk_id']} no longer exists"); ok = False
            elif " ".join(r["answer_quote"].split()) not in " ".join(c["text"].split()):
                print(f"FAIL Q{r['qid']}: quote no longer in {r['gold_chunk_id']}"); ok = False
        elif len(r["notes"]) < 20:
            print(f"FAIL Q{r['qid']}: row without a chunk needs a reason"); ok = False
        if r["owner_confirmed"] not in ("", "yes", "no"):
            print(f"FAIL Q{r['qid']}: owner_confirmed must be blank, yes or no"); ok = False
    if ok:
        print(f"[ok] gold_ceiling.csv: {len(rows)} rows, {len(qids)} questions, every quote still inside its chunk")
    return ok


if __name__ == "__main__":
    sys.exit(0 if test_gold() else 1)
