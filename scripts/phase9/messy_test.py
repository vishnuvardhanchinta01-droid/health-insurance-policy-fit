#!/usr/bin/env python3
"""Phase 9 item 3: messy-query retrieval test, support-found@5 (same question_metrics as the tune results). No answers, no judge.
  (a) HyDE alone: the adopted M3 config, the messy query is the question (1 Haiku call each).
  (b) analyzer rewrites + HyDE: the rankings of [HyDE text, the analyzer's <=3 rewritten queries] fused with RRF k=60, then the frozen xref expansion (fuse_search).
      The analyzer (1 call each, shown all four policies) also gives the routing check: does it name exactly the gold policy?
Results saved after every row; a rerun continues from the cache (data/llm_cache) and from the saved rows. Stops cleanly if the call budget is used up."""
import csv, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
for sub in ("retrieval", "llm", "verify", "round2", "eval", "round3"):
    sys.path.insert(0, str(ROOT / "scripts" / sub))
import client
from app import analyzer as AN
from query_rewrite import run_method, llm_call, fuse_search
from score_v2 import question_metrics

OUT = ROOT / "eval/phase9/messy_results.csv"
COLS = ["qid", "policy_id", "style", "messy", "support_a_hyde", "support_b_analyzer_hyde", "analyzer_policies", "routed_right", "analyzer_intent", "rewrites"]


def main():
    client.set_run("phase9_messy")
    rows = list(csv.DictReader(open(ROOT / "eval/phase7/messy_queries.csv", encoding="utf-8")))
    qs = {q["qid"]: q for q in csv.DictReader(open(ROOT / "eval/questions_v2.csv", encoding="utf-8"))}
    nbs = {n["neighbourhood_id"]: n for n in map(json.loads, open(ROOT / "eval/neighbourhoods_v2.jsonl"))}
    done = {r["qid"]: r for r in csv.DictReader(open(OUT))} if OUT.exists() else {}
    for r in rows:
        if r["qid"] in done:
            continue
        q, pol = qs[r["qid"]], r["policy_id"]
        try:
            hy = llm_call("m3", r["messy"], pol)
            a = AN.analyze(r["messy"], {}, AN.POLICIES)
        except (client.BudgetReached, client.LimitReached) as e:
            print("STOPPED:", e); break
        nb = nbs[q["neighbourhood_id"]]
        ids_a = run_method("baseline", hy["hyde"], pol, k=10)
        ids_b = fuse_search([hy["hyde"]] + a["rewritten_queries"], pol, k=10)
        done[r["qid"]] = dict(qid=r["qid"], policy_id=pol, style=r["style"], messy=r["messy"],
                              support_a_hyde=question_metrics(ids_a, nb, q)["support_found5"], support_b_analyzer_hyde=question_metrics(ids_b, nb, q)["support_found5"],
                              analyzer_policies=";".join(a["policies"]), routed_right=int(a["policies"] == [pol]), analyzer_intent=a["intent"], rewrites=" | ".join(a["rewritten_queries"]))
        with open(OUT, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLS); w.writeheader(); w.writerows(done.values())
    d = list(done.values())
    print(f"done {len(d)} of {len(rows)}")
    if d:
        m = lambda k: sum(float(x[k]) for x in d) / len(d)
        print(f"support-found@5 (a) HyDE alone {m('support_a_hyde'):.3f} | (b) analyzer+HyDE {m('support_b_analyzer_hyde'):.3f} | routed right {sum(int(x['routed_right']) for x in d)} of {len(d)}")
        print("better/worse/same (b vs a):", sum(float(x['support_b_analyzer_hyde']) > float(x['support_a_hyde']) for x in d), sum(float(x['support_b_analyzer_hyde']) < float(x['support_a_hyde']) for x in d), sum(float(x['support_b_analyzer_hyde']) == float(x['support_a_hyde']) for x in d))


main()
