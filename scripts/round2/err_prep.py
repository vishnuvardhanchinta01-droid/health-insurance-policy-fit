"""Round 2 step 1: error-analysis batches for tune_D. Every tune answer that was not correct and not rightly-abstained (old judge) is classified by a fresh agent."""
import csv
import json
import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from r2common import *

INSTR = """You classify why a system answer to a health-insurance policy question was not good. Use ONLY the items in this file (no other file, no web, no outside knowledge).
For each item you get: QUESTION, EXPECTED answer (written from the NEIGHBOURHOOD, the policy text that holds the facts), the NEIGHBOURHOOD, the RETRIEVED passages the system saw (with their chunk ids) and the SYSTEM ANSWER.
Choose exactly one class:
 a = retrieval miss: no chunk that supports the expected answer is among the retrieved passages (the system could not have answered from what it saw)
 b = support was retrieved but the answer is incomplete (missed a condition, an exception, a figure or a second chunk)
 c = the system abstained although the retrieved passages contain the answer
 d = the system added details that are in no retrieved passage (invention or outside knowledge)
 e = judge or gold flaw: the system answer is actually fine, or the question or expected answer is unclear or wrong
If two classes fit, take the one that is the first cause. Output one JSON file (path in your task): {"<id>": {"class": "a|b|c|d|e", "reason": "<one line>", "passage_ids": ["<chunk ids that matter>"]}, ...} with every id and nothing else.
"""
ch = chunks()
qs, nbs = questions(), neighbourhoods()
ans = answers("tune_D")
old = {r["qid"]: r["verdict"] for r in csv.DictReader(open(ROOT / "eval/judgements_v2_agents.csv")) if r["run"] == "tune_D"}
todo = [q for q in ans if old[q] not in ("correct", "rightly-abstained")]
print(len(todo), "items to classify")
(IO / "err").mkdir(parents=True, exist_ok=True)
mapping = {}
for b in range(0, len(todo), 8):
    n = b // 8 + 1
    items = {}
    for j, qid in enumerate(todo[b:b + 8], 1):
        q, a = qs[qid], ans[qid]
        iid = f"E{n:02d}-{j:02d}"
        items[iid] = dict(question=q["question"], expected_answer=q["expected_answer"], neighbourhood=nb_text(nbs[q["neighbourhood_id"]]),
                          retrieved="\n\n".join(f"[{c}] {t}" for _, c, t in passages(a, ch)), system_answer=a["answer"])
        mapping[iid] = dict(qid=qid, batch=n, old_verdict=old[qid])
    json.dump(dict(instructions=INSTR, items=items), open(IO / "err" / f"ebatch_{n:02d}.json", "w"), indent=1, ensure_ascii=False)
json.dump(mapping, open(IO / "err" / "emap.json", "w"), indent=1)
