"""Round 2 step 6: retrieval metrics on the final set (answerable questions): plain BM25, D-old retrieval, D-new retrieval (same as D-old, no reranker adopted), random floor."""
import csv, json, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).parent.parent / "eval")); sys.path.insert(0, str(Path(__file__).parent.parent / "retrieval"))
from r2common import *
from search import Searcher
from score_phase2 import ALL_CONFIGS
from score_v2 import question_metrics, MET, random_floor
nbs = neighbourhoods("eval/neighbourhoods_v2_final.jsonl"); qs = [q for q in questions("eval/questions_v2_final.csv").values() if q["type"] == "answerable"]
s = Searcher(dense=True); cfgs = {n: next(c for c in ALL_CONFIGS if c.name == n) for n in ("bm25|plain|noexp|parent", "hybrid|prefix|expand|parent")}
pool = {p: [c["chunk_id"] for c in map(json.loads, open(ROOT / f"data/parsed/chunks/{p}.jsonl")) if ":wording:" in c["chunk_id"]] for p in POLICIES}
rng = random.Random(7); out = []
def agg(name, items):
    for sl, f in (("all", lambda q: True), ("difficulty=direct", lambda q: q["difficulty"] == "direct"), ("difficulty=indirect", lambda q: q["difficulty"] == "indirect"), ("multi", lambda q: q["needs_multi"] == "True"),
                  *[(p, (lambda p: lambda q: q["policy_id"] == p)(p)) for p in POLICIES]):
        ms = [m for q, m in items if f(q)]
        if ms: out.append(dict(system=name, slice=sl, n=len(ms), **{k: round(sum(m[k] for m in ms) / len(ms), 3) for k in MET}))
for name, cn in (("plain BM25 (C)", "bm25|plain|noexp|parent"), ("hybrid frozen (D-old = D-new retrieval)", "hybrid|prefix|expand|parent")):
    agg(name, [(q, question_metrics(s.search(q["question"], q["policy_id"], cfgs[cn], k=10), nbs[q["neighbourhood_id"]], q)) for q in qs])
agg("random floor", [(q, random_floor(pool, nbs[q["neighbourhood_id"]], q, rng)) for q in qs])
with open(R2 / "final_retrieval_results.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
for r in out:
    if r["slice"] in ("all", "difficulty=direct", "difficulty=indirect", "multi"): print(r["system"], r["slice"], r["n"], "sec5", r["section_hit5"], "sup5", r["support_found5"], "anc5", r["anchor_hit5"], "cov10", r["coverage10"])
