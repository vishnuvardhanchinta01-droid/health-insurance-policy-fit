#!/usr/bin/env python3
"""v2 Step 3 (e): eval/sanity_v2_15.csv for the owner: 9 answerable (mixed policies, 3 needs_multi) + 3 not-stated (with the BM25 nearest chunks)
+ 3 judge-calibration rows (added in step 5, see scripts/eval/judge.py calibration). Owner columns empty. Run: .venv/bin/python scripts/eval/build_sanity_v2.py
"""
import csv
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "retrieval"))
from search import Config, Searcher  # noqa: E402

OWNER = ["your_verdict (ok / bad question / wrong expected answer)", "your_note"]
FIELDS = ["item", "kind", "qid", "policy_id", "question", "expected_answer", "support_ids", "needs_multi", "text_shown", "answer_shown"] + OWNER


def main():
    q = list(csv.DictReader(open(ROOT / "eval/questions_v2.csv")))
    nbs = {}
    for l in open(ROOT / "eval/neighbourhoods_v2.jsonl", encoding="utf-8"):
        n = json.loads(l)
        nbs[n["neighbourhood_id"]] = n
    rng = random.Random(42)
    ans = [r for r in q if r["type"] == "answerable"]
    multi = [r for r in ans if r["needs_multi"] == "True"]
    single = [r for r in ans if r["needs_multi"] != "True"]
    pols = ["tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire"]
    pick = []
    for pool, n in ((multi, 3), (single, 6)):
        pool = pool[:]
        rng.shuffle(pool)
        chosen = []
        for pol in pols * 2:                     # round robin over policies so every policy shows up
            for r in pool:
                if r["policy_id"] == pol and r not in chosen and r["neighbourhood_id"] not in {c["neighbourhood_id"] for c in pick + chosen}:
                    chosen.append(r)
                    break
            if len(chosen) == n:
                break
        pick += chosen
    ns = [r for r in q if r["type"] == "not_stated"]
    ns_pick = []
    for pol in ["tata_medicare_plus", "care_classic", "niva_aspire"]:
        ns_pick.append(rng.choice([r for r in ns if r["policy_id"] == pol]))
    s = Searcher(dense=False)
    rows = []
    for r in pick:
        nb = nbs[r["neighbourhood_id"]]
        rows.append(dict(kind="answerable", qid=r["qid"], policy_id=r["policy_id"], question=r["question"], expected_answer=r["expected_answer"], support_ids=r["support_ids"],
                         needs_multi=r["needs_multi"], text_shown="\n\n".join(f"[{c['id']}] {c['text']}" for c in nb["chunks"]), answer_shown=""))
    chunks = {}
    for pol in pols:
        for line in open(ROOT / "data/parsed/chunks" / f"{pol}.jsonl"):
            c = json.loads(line)
            chunks[c["chunk_id"]] = c
    for r in ns_pick:
        top = s.search(r["question"], r["policy_id"], Config("bm25"), k=3)
        rows.append(dict(kind="not_stated", qid=r["qid"], policy_id=r["policy_id"], question=r["question"], expected_answer=r["expected_answer"], support_ids="", needs_multi="",
                         text_shown="NEAREST RETRIEVED CHUNKS (BM25 top 3 over the whole policy):\n\n" + "\n\n".join(f"[{i.split(':', 2)[2]}] {chunks[i]['text'].strip()}" for i in top), answer_shown=""))
    for n, r in enumerate(rows, 1):
        r["item"] = n
        for c in OWNER:
            r[c] = ""
    with open(ROOT / "eval/sanity_v2_15.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows({k: r.get(k, "") for k in FIELDS} for r in rows)
    print(len(rows), "rows (calibration rows are added in step 5)")
    for r in rows:
        print(" ", r["kind"], r["qid"], r["needs_multi"])


if __name__ == "__main__":
    main()
