#!/usr/bin/env python3
"""Round 2 step 4: {rerank off, on} x {expand on, off} on the TUNE split (answerable, n=51). No LLM. Writes eval/round2/rerank_tune_results.csv/.json."""
import csv, json, sys, time
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).parent.parent / "eval"))
from r2common import *
from rerank import Reranker
from search import Searcher
from score_v2 import question_metrics, MET

if __name__ == "__main__":
    nbs = neighbourhoods(); qs = [q for q in questions().values() if q["split"] == "tune" and q["type"] == "answerable"]
    rr = Reranker(Searcher(dense=True)); out = []; per = {}
    for rerank in (False, True):
        for expand in (False, True):
            name = f"rerank={'on' if rerank else 'off'}|expand={'on' if expand else 'off'}"
            t0 = time.time(); items = []
            for q in qs:
                ranked = rr.search(q["question"], q["policy_id"], rerank, expand, 10)
                items.append((q, question_metrics(ranked, nbs[q["neighbourhood_id"]], q)))
            sec = (time.time() - t0) / len(qs)
            slices = {"all": lambda q: True, "persona": lambda q: q["style"] == "persona", "reassure": lambda q: q["policy_id"] == "niva_reassure",
                      "multi": lambda q: q["needs_multi"] == "True", **{p: (lambda p: lambda q: q["policy_id"] == p)(p) for p in POLICIES}}
            for sn, f in slices.items():
                ms = [m for q, m in items if f(q)]
                out.append(dict(config=name, slice=sn, n=len(ms), sec_per_q=round(sec, 3), **{k: round(sum(m[k] for m in ms) / len(ms), 3) for k in MET}))
            per[name] = {q["qid"]: m for q, m in items}
    with open(R2 / "rerank_tune_results.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
    json.dump(per, open(R2 / "rerank_tune_runs.json", "w"))
    for r in out:
        if r["slice"] in ("all", "persona", "reassure", "multi") or True:
            print(r["config"], r["slice"], r["n"], "sec/q", r["sec_per_q"], "sec5", r["section_hit5"], "sup5", r["support_found5"], "anc5", r["anchor_hit5"], "cov10", r["coverage10"])
