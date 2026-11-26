"""E8c + E9 (no LLM): final-set tables from existing judged files, for the FULL 65 (the headline) and for 65 minus the excluded ids
(owner-flagged 3 + lint 21, see eval/phase8/excluded_ids.json; the 3 flagged are a subset of the lint ids). Nothing is dropped from the published result.
Ladder (Haiku judge, judgements_haiku.csv + ladder_runs.jsonl): per rung verdict counts, Verifier refusals, LLM calls per question, seconds per question.
Round 2 (agent judge, judgements_r2.csv): A, C, D-old, D-new. Haiku re-judge of D-new for comparison."""
import csv, json
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
EX = set(json.load(open(ROOT / "eval/phase8/excluded_ids.json"))["union"])
runs = [json.loads(l) for l in open(ROOT / "eval/phase7/ladder_runs.jsonl")]
usage = list(csv.DictReader(open(ROOT / "eval/phase7/usage.csv")))
hj = list(csv.DictReader(open(ROOT / "eval/phase7/judgements_haiku.csv"))); rj = list(csv.DictReader(open(ROOT / "eval/round2/judgements_r2.csv")))
fin = {r["qid"] for r in csv.DictReader(open(ROOT / "eval/questions_v2_final.csv"))}
rows = []


def verdict_row(name, judged, population, qids, extra=None):
    js = [j for j in judged if j["qid"] in qids]
    c = Counter(j["verdict"] for j in js)
    ns = [j for j in js if j["type"] == "not_stated"]
    r = dict(table=name, population=population, n=len(js), correct=c["correct"], partly=c["partly_correct"], wrong=c["wrong"], rightly_abstained=c["rightly_abstained"], n_not_stated=len(ns),
             wrongly_abstained=c["wrongly_abstained"], unsupported_addition=sum(str(j.get("unsupported_addition")) == "True" for j in js), correct_plus_rightly=c["correct"] + c["rightly_abstained"])
    r.update(extra or {})
    rows.append(r)


for pop, qids in (("full_65", fin), (f"excluding_{len(EX)}", fin - EX)):
    for rung in ("R0c", "R1", "R2", "R3", "R1a"):
        rs = [r for r in runs if r["rung"] == rung and r["qid"] in qids]
        verdict_row(f"ladder_{rung}", [j for j in hj if j["answer_run"] == f"ladder_{rung}"], pop, qids,
                    dict(verifier_refusals=sum(r["refused"] for r in rs), llm_calls_per_q=round(sum(r["calls"] for r in rs) / len(rs), 2), seconds_per_q=round(sum(r["seconds"] for r in rs) / len(rs), 1)))
    verdict_row("D-new rejudged by haiku", [j for j in hj if j["answer_run"] == "final_Dnew"], pop, qids)
    for run, label in (("final_A", "A (LLM only)"), ("final_C", "C (naive RAG)"), ("final_Dold", "D-old"), ("final_Dnew", "D-new")):
        verdict_row(f"round2_{label}", [j for j in rj if j["run"] == run], pop, qids)
with open(ROOT / "eval/phase8/final_tables.csv", "w", newline="") as f:
    cols = list(dict.fromkeys(k for r in rows for k in r)); w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
for r in rows: print({k: v for k, v in r.items() if k not in ("n_not_stated",)})
# seconds as logged include cached replays? count uncached ladder calls in usage.csv as a cross-check
print(Counter((u["run"], u["cached"]) for u in usage if "ladder" in u["run"]))
