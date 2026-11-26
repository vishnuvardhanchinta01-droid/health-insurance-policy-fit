"""E2: risk-coverage for the final system (ladder rung R1: HyDE retrieval + composer v2) on the 65 final questions, Claude Haiku verdicts.
No LLM call: answers come from eval/phase7/ladder_answers.csv (run ladder_R1), verdicts from eval/phase7/judgements_haiku.csv (run g_haiku_ladder_R1),
and the HyDE query of each question from eval/phase8/r1_hyde_queries.jsonl. If that file is missing it is rebuilt from the LLM cache only
(LLM_CACHE_DIR, default data/llm_cache; a cache miss stops the script instead of calling a model).
Population = answers the system actually gave (verdict correct / partly_correct / wrong); abstentions are not answers at any threshold.
Confidence 1 = top fused (RRF) score of the frozen hybrid retrieval run on the HyDE query (the retrieval the final system uses).
Confidence 2 = 10 * Verifier pass + number of distinct cited chunks that were retrieved.
Thresholds = the 10 deciles of the confidence values; an answer is kept when confidence >= threshold. Right = correct only; partly_correct and wrong are errors.
  PYTHONPATH=scripts .venv/bin/python scripts/phase8/e2_risk_coverage.py      (then scripts/phase8/e2_plot.py with a python that has matplotlib)"""
import csv
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
for p in ("scripts", "scripts/retrieval", "scripts/llm", "scripts/verify"):
    sys.path.insert(0, str(ROOT / p))
from app.common import searcher, passage_dict
from verifier import check_answer, CITE

ANSWERS, JUDGE, RUN, JRUN = ROOT / "eval/phase7/ladder_answers.csv", ROOT / "eval/phase7/judgements_haiku.csv", "ladder_R1", "g_haiku_ladder_R1"
HYDE = ROOT / "eval/phase8/r1_hyde_queries.jsonl"


def hyde_queries(rows, judge):
    """qid -> HyDE text. Read from HYDE; otherwise rebuilt from the LLM cache with no model call allowed."""
    if HYDE.exists():
        return {r["qid"]: r["hyde"] for r in map(json.loads, open(HYDE, encoding="utf-8"))}
    import client
    client.CACHE = Path(os.environ.get("LLM_CACHE_DIR", ROOT / "data/llm_cache"))
    client._log_usage = lambda *a, **k: None          # cache reads only; nothing is appended to usage.csv
    client.RUN["max_calls"] = 0                         # any cache miss raises MaxCallsReached
    os.environ.setdefault("LLM_PROVIDER", "claude_cli")  # the provider the ladder ran on
    import query_rewrite as qr
    out = {}
    with open(HYDE, "w", encoding="utf-8") as f:
        for a in rows:
            pol = judge[a["qid"]]["policy_id"]
            h = qr.llm_call("m3", a["question"], pol)["hyde"]
            if qr.run_method("m3", a["question"], pol, k=5, rewrites={"hyde": h}) != a["retrieved_ids"].split(";"):
                sys.exit(f"{a['qid']}: cached HyDE query does not reproduce the stored retrieval")
            out[a["qid"]] = h
            f.write(json.dumps({"qid": a["qid"], "policy_id": pol, "hyde": h}, ensure_ascii=False) + "\n")
    return out


def main():
    s, cfg = searcher()
    judge = {r["qid"]: r for r in csv.DictReader(open(JUDGE, encoding="utf-8")) if r["run"] == JRUN}
    rows = [a for a in csv.DictReader(open(ANSWERS, encoding="utf-8")) if a["run"] == RUN]
    hyde = hyde_queries(rows, judge)
    items = []
    for a in rows:
        j = judge[a["qid"]]
        if j["verdict"] not in ("correct", "partly_correct", "wrong"):
            continue
        c1 = s.passage_ranking(hyde[a["qid"]], j["policy_id"], cfg)[0][1]
        ids = a["retrieved_ids"].split(";")
        texts = passage_dict(ids)
        v = check_answer(a["answer"], texts)
        n_cited = len({c for c in CITE.findall(a["answer"]) if c in texts})
        items.append(dict(set="final", qid=a["qid"], verdict=j["verdict"], right=int(j["verdict"] == "correct"), c1=c1, verifier_ok=int(v["ok"]), n_cited=n_cited,
                          c2=10 * int(v["ok"]) + n_cited))
    out = []
    for var, key in (("top_retrieval_score", "c1"), ("verifier_plus_cited", "c2")):
        vals = sorted(i[key] for i in items)
        for k in range(10):
            t = vals[int(k * len(vals) / 10)]
            kept = [i for i in items if i[key] >= t]
            out.append(dict(set="final", variant=var, threshold=round(t, 5), n_answered=len(kept), n_population=len(items), coverage=round(len(kept) / len(items), 3),
                            accuracy=round(sum(i["right"] for i in kept) / len(kept), 3)))
    with open(ROOT / "eval/phase8/risk_coverage.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
    with open(ROOT / "eval/phase8/risk_coverage_items.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(items[0])); w.writeheader(); w.writerows(items)
    for r in out:
        print(r["variant"], r["threshold"], r["n_answered"], r["coverage"], r["accuracy"])


if __name__ == "__main__":
    main()
