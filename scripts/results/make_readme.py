#!/usr/bin/env python3
"""Build README.md from scripts/results/readme_template.md and the result files. No LLM, no network.
  .venv/bin/python scripts/results/make_readme.py
Every number in the results section is read from a file under eval/; nothing is typed by hand.
Exit code 1 (README still written) if a table row is missing, e.g. the retrieval metrics need scripts/eval/retrieval_metrics.py first."""
import csv
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
R = lambda p: list(csv.DictReader(open(ROOT / p, encoding="utf-8")))
problems = []


def table(head, rows, align=None):
    out = ["| " + " | ".join(head) + " |", "|" + "|".join(["---"] + ["---:"] * (len(head) - 1)) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def pct(x):
    return f"{100 * float(x):.0f}%"


def wilson(k, n, z=1.96):
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    a = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return round(100 * (c - a) / d), round(100 * (c + a) / d)


# ---------- 4.1 retrieval
ret = {r["system"]: r for r in R("eval/retrieval_final_metrics.csv")} if (ROOT / "eval/retrieval_final_metrics.csv").exists() else {}
ORDER = ["Random chunks of the right policy (floor)", "Keyword search (BM25)", "Embedding search (bge-small)", "Hybrid: BM25 + embeddings, rank fusion",
         "Hybrid + chunk titles + cross-references (frozen)", "Final system: HyDE query + frozen retrieval"]
rows = []
for s in ORDER:
    if s not in ret:
        problems.append("retrieval row missing: " + s)
        continue
    r = ret[s]
    name = f"**{s}**" if s.startswith("Final") else s
    rows.append([name] + [f"{float(r[c]):.3f}" for c in ("hit1", "hit3", "hit5", "recall1", "recall3", "recall5", "mrr5", "ndcg5")])
RETRIEVAL = table(["system", "Hit@1", "Hit@3", "Hit@5", "Recall@1", "Recall@3", "Recall@5", "MRR@5", "nDCG@5"], rows)
reading = ""
if all(s in ret for s in ORDER):
    live = [ret[s] for s in ORDER[1:5]]
    best = max(live, key=lambda r: float(r["mrr5"]))
    f = ret[ORDER[5]]
    reading = (f"The final system finds a gold chunk in its top 5 for {pct(f['hit5'])} of the questions and ranks one first for {pct(f['hit1'])}, with MRR@5 {float(f['mrr5']):.3f}. "
               f"The best search without HyDE is \"{best['system']}\" (Hit@5 {pct(best['hit5'])}, MRR@5 {float(best['mrr5']):.3f}); the random floor is at {pct(ret[ORDER[0]]['hit5'])}.")
else:
    reading = "_Rows for embedding and hybrid search are missing: run `scripts/eval/retrieval_metrics.py`, then rerun this script._"

# ---------- 4.2 answers, 30 questions
bb = {r["system"]: r for r in R("eval/phase9/baseline_b_table.csv")}
A30 = [("LLM alone, no documents", "A (LLM only)"), ("Whole policy wording pasted in the prompt", "B (wording pasted)"), ("Naive RAG", "C (naive RAG)"),
       ("Improved RAG (hybrid search, policy filter)", "D-new"), ("**Final system (adds HyDE query rewriting)**", "R1 (HyDE) default")]
rows = []
for lab, key in A30:
    r = bb[key]
    n, c, w, ra, wa = (int(r[k]) for k in ("n", "correct", "wrong", "rightly_abstained", "wrongly_abstained"))
    rows.append([lab, c, n - c - w - ra - wa, w, ra, wa, pct(int(r["correct_plus_rightly_abstained"]) / n)])
ANS30 = table(["system (same 30 questions)", "correct", "partly", "wrong", "rightly abstained (of 6)", "wrongly abstained", "accuracy"], rows)
b, f30 = bb["B (wording pasted)"], bb["R1 (HyDE) default"]
ANS30_READING = (f"Pasting the whole wording answers the most questions ({b['correct']} correct) but gets {b['wrong']} wrong and abstains rightly on only {b['rightly_abstained']} of the 6 unanswerable ones. "
                 f"The final system gets {f30['wrong']} wrong and abstains rightly on {f30['rightly_abstained']} of 6.")

# ---------- 4.2 repeat runs
rs = json.load(open(ROOT / "eval/repeat/summary.json"))
n = rs["n_questions"]
rows = []
for key, lab in (("final", "Final system"), ("B", "Whole policy wording pasted in")):
    d = rs["systems"][key]
    acc = list(d["correct_plus_rightly_abstained"].values())
    rows.append([lab, ", ".join(f"{a}/{n}" for a in acc), ", ".join(str(w) for w in d["wrong"].values()), f"{100 * d['mean']:.1f}%", f"{100 * d['min']:.1f}% to {100 * d['max']:.1f}%"])
REPEAT = table(["system", "correct + rightly abstained, runs 1 to " + str(len(rs["runs"])), "wrong per run", "mean accuracy", "range"], rows)
pb, mc = rs["paired_bootstrap"], rs["mcnemar"]
lo, hi = pb["ci95"]
spread = {k: max(rs['systems'][k]['correct_plus_rightly_abstained'].values()) - min(rs['systems'][k]['correct_plus_rightly_abstained'].values()) for k in ('final', 'B')}
gap1 = rs['systems']['final']['correct_plus_rightly_abstained']['1'] - rs['systems']['B']['correct_plus_rightly_abstained']['1']
sig = lo > 0 or hi < 0
REPEAT += (f"\n\nPaired tests on the same {n} questions. McNemar (exact), per run: " + "; ".join(f"run {r}: final only right {m['final_only_right']}, whole wording only right {m['B_only_right']}, p = {m['p']:.2f}" for r, m in mc.items())
           + f". Paired bootstrap over questions (each question's success rate averaged over the runs, {rs['boot_n']:,} resamples): final minus whole wording = {100 * pb['mean_diff']:+.1f} points, 95% interval {100 * lo:+.1f} to {100 * hi:+.1f}; "
           f"{pb['questions_final_better']} questions better for the final system, {pb['questions_B_better']} better for the whole wording, {pb['questions_equal']} equal.\n\n"
           + ("**The difference is distinguishable from noise at this sample size.**" if sig else
              f"**Not distinguishable from noise at 30 questions.** The final system is ahead in every run and its range does not overlap the baseline's, but the paired interval includes zero and no single-run McNemar test is significant, so the data are consistent with no real difference; the sign is consistent, the size is uncertain. "
              f"Run-to-run spread (highest minus lowest run) is {spread['final']} answer(s) of 30 for the final system and {spread['B']} for the whole wording, against a gap of {gap1} answers in run 1."))

# ---------- 4.3 answers, 65 questions
ft = {(r["table"], r["population"]): r for r in R("eval/phase8/final_tables.csv")}
A65 = [("LLM alone, no documents (abstains on everything)", "round2_A (LLM only)"), ("Improved RAG (hybrid search, policy filter)", "D-new rejudged by haiku"), ("**Final system (adds HyDE query rewriting)**", "ladder_R1")]
rows = []
for lab, key in A65:
    r = ft[(key, "full_65")]
    rows.append([lab, r["correct"], r["partly"], r["wrong"], r["rightly_abstained"], r["wrongly_abstained"], pct(int(r["correct_plus_rightly"]) / int(r["n"]))])
ANS65 = table(["system (same 65 questions)", "correct", "partly", "wrong", f"rightly abstained (of {ft[('ladder_R1', 'full_65')]['n_not_stated']})", "wrongly abstained", "accuracy"], rows)

# ---------- 4.4 cost
cost = R("eval/phase9/cost_benchmark.csv")
rows = []
for s, lab, tool_only in (("A", "LLM alone", False), ("C", "Retrieved passages and parameters, no cost engine", False), ("E", "Agent with the cost engine", False), ("E", "Agent with the cost engine, leaving out the 4 cases its tool had no field for", True)):
    rs = [r for r in cost if r["system"] == s and (not tool_only or r["e_tool_gap"] in ("", "False", "0", "false"))]
    k = sum(r["exact"] == "True" for r in rs)
    lo, hi = wilson(k, len(rs))
    rows.append([lab, len(rs), k, f"{round(100 * k / len(rs))}%", f"{lo}-{hi}%"])
COST = table(["system", "cases", "exact", "rate", "95% interval"], rows)
raw = [json.loads(l) for l in open(ROOT / "eval/phase9/cost_benchmark_raw.jsonl")]
searches = [x for r in raw if r["system"] == "E" for x in r.get("search", [])]
HYDE_SEARCHES = str(sum(x == "hyde" for x in searches))
if any(x != "hyde" for x in searches) or not searches:
    problems.append("cost benchmark: the agent rows are not all from HyDE searches (or the search method was not recorded); fix the text in 4.4")

# ---------- 4.5 verifier
lab = {"drop_not": 'dropped "not"', "change_number": "changed number", "opposite_word": "opposite word", "cross_policy": "sentence from another policy", "control": "unmodified controls (should not be flagged)", "ALL injected": "**all planted errors**"}
rows = [[lab[r["kind"]], r["n"], r["v3_tightened"]] for r in R("eval/phase8/adversarial_results.csv")]
VERIFIER = table(["case", "sentences", "flagged by the current Verifier"], rows)

# ---------- 4.6 reports
ck = json.load(open(ROOT / "eval/phase456/report_checks.json"))
REPORTS = table(["check", "passed"], [[n, "%d of %d" % tuple(ck[k])] for n, k in (("cited chunk ids exist", "chunk_ids"), ("quotes are verbatim", "quotes_verbatim"), ("quotes found in the policy file", "quotes_in_file"), ("figures match the cost engine", "figures"), ("disclaimer present", "disclaimer"))])

# ---------- 4.7 risk-coverage
seen, rc = set(), []
for r in R("eval/phase8/risk_coverage.csv"):
    if r["set"] == "final" and r["variant"] == "top_retrieval_score" and r["coverage"] not in seen:
        seen.add(r["coverage"])
        rc.append([f"{float(r['coverage']) * 100:.1f}%", f"{float(r['accuracy']) * 100:.1f}%", r["n_answered"]])
RISK = table(["coverage (share answered)", "accuracy among answered", "answered"], rc)

text = (ROOT / "scripts/results/readme_template.md").read_text(encoding="utf-8")
for k, v in dict(RETRIEVAL=RETRIEVAL, RETRIEVAL_READING=reading, ANSWERS30=ANS30, ANSWERS30_READING=ANS30_READING, REPEAT=REPEAT, ANSWERS65=ANS65, COST=COST, HYDE_SEARCHES=HYDE_SEARCHES, VERIFIER=VERIFIER, REPORTS=REPORTS, RISK=RISK).items():
    text = text.replace(f"@@{k}@@", v)
assert "@@" not in text, "unfilled placeholder"
(ROOT / "README.md").write_text(text, encoding="utf-8")
print("wrote README.md,", len(text.splitlines()), "lines")
for p in problems:
    print("PROBLEM:", p)
sys.exit(1 if problems else 0)
