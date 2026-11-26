#!/usr/bin/env python3
"""Repeat runs: is "final system 87% vs whole wording pasted in 80%" (30 questions) more than run-to-run noise?
The same 30 questions as README 4.2 (eval/phase9/baseline_b_subset.json). Two systems, 3 runs each:
  final = the default clause path (HyDE retrieval + answer prompt v2 + Verifier), the same call as ladder rung R1
  B     = the whole wording of the question's policy pasted into the prompt (scripts/phase9/baseline_b.py)
Run 1 is the stored run (answers already in eval/phase7/ladder_runs.jsonl and eval/phase9/baseline_b_runs.jsonl, judgements already on disk), so the
headline numbers stay as they are. Runs 2 and 3 are new: the run number is part of every cache key (client.set_salt), so they are fresh model samples
and never cache hits. The HyDE query of the final system is NOT salted: it is made once per question (in this folder's cache it was not yet there, so run 2 pays 1 call per question, run 3 reads it), so repeats vary the composer and the baseline answer
but not retrieval. The judge is Haiku with judge_v2.md, as everywhere.
  answers [--runs 2 3]   write answers to eval/repeat/runs.jsonl (resumable; stops cleanly at the call budget)
  judge   [--runs 2 3]   Haiku judge_v2 on each new run -> eval/repeat/judgements.csv
  table                  eval/repeat/results.csv (one row per question, system, run) and eval/repeat/summary.json; prints mean/range and the paired tests (no LLM)
  PYTHONPATH=scripts LLM_PROVIDER=claude_cli LLM_MAX_CALLS=<count+budget> .venv/bin/python scripts/eval/repeat_runs.py answers
"""
import argparse
import csv
import json
import math
import os
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
for sub in ("", "llm", "round2", "phase7", "phase9", "retrieval", "verify"):
    sys.path.insert(0, str(ROOT / "scripts" / sub) if sub else str(ROOT / "scripts"))
import client

OUT = ROOT / "eval/repeat"
RUNS = OUT / "runs.jsonl"
INPUT = OUT / "judge_input.csv"
JUDGED = OUT / "judgements.csv"
RESULTS = OUT / "results.csv"
SUMMARY = OUT / "summary.json"
SUBSET = ROOT / "eval/phase9/baseline_b_subset.json"
SYSTEMS = ("final", "B")
GOOD = ("correct", "rightly_abstained")          # accuracy = (correct + rightly abstained) / questions, as in the README
COLS = ["run", "split", "system", "batch", "opaque_id", "qid", "question", "answer", "cites", "cited_chunk_ids", "retrieved_ids", "abstained", "prompt_sha256"]
BOOT_N, BOOT_SEED = 10000, 7


def questions():
    keep = set(json.load(open(SUBSET))["qids"])
    return [q for q in csv.DictReader(open(ROOT / "eval/questions_v2_final.csv", encoding="utf-8")) if q["qid"] in keep]


def load_runs():
    return {(r["system"], r["run"], r["qid"]): r for r in map(json.loads, open(RUNS))} if RUNS.exists() else {}


def keep_hyde_unsalted():
    """HyDE (retrieval/query_rewrite.run_method) is made on the cache of the stored run: the salt is lifted for that one call and put back."""
    import query_rewrite
    orig = query_rewrite.run_method

    def run_method(*a, **k):
        salt = client.RUN["salt"]
        client.set_salt(None)
        try:
            return orig(*a, **k)
        finally:
            client.set_salt(salt)
    query_rewrite.run_method = run_method


def answer_final(q):
    from app.ask import ask_policy
    r = ask_policy(q["question"], q["policy_id"], version="v2", log_queue=False, method="m3")
    return dict(answer=r["answer"], retrieved_ids=";".join(r["ids"]), refused=r["refused"], abstained=r["abstained"])


def answer_b(q, system_text, build_user):
    text = client.generate(system_text, build_user(q["policy_id"], q["question"]))
    abst = text.strip().lower().startswith("not stated") or ("not stated in the provided policy text" in text.lower() and "[" not in text)
    return dict(answer=text, retrieved_ids="", refused=False, abstained=abst)


def cmd_answers(runs):
    import baseline_b as BB
    keep_hyde_unsalted()
    client.set_run("repeat_runs")
    done = load_runs()
    system_text = BB.system_text()
    for n in runs:
        client.set_salt(f"run{n}")
        for q in questions():
            for system in SYSTEMS:
                key = (system, str(n), q["qid"])
                if key in done:
                    continue
                try:
                    res = answer_final(q) if system == "final" else answer_b(q, system_text, BB.build_user)
                except client.MaxCallsReached as e:
                    left = sum((s, str(m), x["qid"]) not in done for m in runs for x in questions() for s in SYSTEMS)
                    print(f"STOPPED at the call budget ({e}). {len(done)} answers saved, {left} left. Raise LLM_MAX_CALLS and rerun the same command.")
                    client.set_salt(None)
                    sys.exit(3)
                rec = dict(system=system, run=str(n), qid=q["qid"], **res)
                OUT.mkdir(parents=True, exist_ok=True)
                with open(RUNS, "a") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                done[key] = rec
                print(system, "run", n, q["qid"], "refused" if res["refused"] else "", flush=True)
    client.set_salt(None)


def write_judge_input(runs):
    qd = {q["qid"]: q for q in questions()}
    rows = []
    for (system, run, qid), r in load_runs().items():
        if int(run) not in runs:
            continue
        rows.append(dict(run=f"rep_{system}_{run}", split="final", system=system, batch=0, opaque_id=qid, qid=qid, question=qd[qid]["question"], answer=r["answer"], cites="",
                         cited_chunk_ids="", retrieved_ids=r["retrieved_ids"], abstained=r["abstained"], prompt_sha256=""))
    with open(INPUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)


def cmd_judge(runs):
    os.environ.setdefault("JUDGE_TAG", "haiku")
    os.environ.setdefault("JUDGE_PROVIDER", "claude_cli")
    os.environ.setdefault("JUDGE_MODEL", "haiku")
    import judge_llm as JL
    JL.OUT = JUDGED
    client.set_run("repeat_judge")
    OUT.mkdir(parents=True, exist_ok=True)
    write_judge_input(runs)
    for n in runs:
        client.set_salt(f"run{n}")
        for system in SYSTEMS:
            label = f"rep_{system}_{n}"
            JL.judge_run(label, str(INPUT.relative_to(ROOT)), label, "eval/questions_v2_final.csv", "eval/neighbourhoods_v2_final.jsonl")
            print("judged", label, flush=True)
    client.set_salt(None)


# ---------------- table and tests (no LLM) ----------------
def verdicts():
    """{(system, run, qid): verdict}. Run 1 comes from the stored judgements of the headline runs; runs 2 and 3 from eval/repeat/judgements.csv."""
    keep = {q["qid"] for q in questions()}
    v = {}
    for system, path, run in (("final", "eval/phase7/judgements_haiku.csv", "g_haiku_ladder_R1"), ("B", "eval/phase9/baseline_b_judgements.csv", "g_haiku_p9_B")):
        for r in csv.DictReader(open(ROOT / path)):
            if r["run"] == run and r["qid"] in keep:
                v[(system, "1", r["qid"])] = r["verdict"]
    if JUDGED.exists():
        for r in csv.DictReader(open(JUDGED)):
            _, system, n = r["run"].replace("g_haiku_", "").split("_")
            v[(system, n, r["qid"])] = r["verdict"]
    return v


def binom_two_sided(k, n):
    """Exact two-sided p for k of n under p = 0.5 (McNemar's exact test uses the discordant pairs)."""
    if n == 0:
        return 1.0
    p = sum(math.comb(n, i) for i in range(n + 1) if math.comb(n, i) <= math.comb(n, k)) / 2 ** n
    return min(1.0, p)


def cmd_table():
    OUT.mkdir(parents=True, exist_ok=True)
    v = verdicts()
    runs = sorted({r for (_, r, _) in v}, key=int)
    qids = sorted({q for (_, _, q) in v})
    qd = {q["qid"]: q for q in questions()}
    complete = [r for r in runs if all((s, r, q) in v for s in SYSTEMS for q in qids)]
    rows = [dict(system=s, run=r, qid=q, policy=qd[q]["policy_id"], type=qd[q]["type"], verdict=v[(s, r, q)], success=int(v[(s, r, q)] in GOOD)) for s in SYSTEMS for r in complete for q in qids]
    with open(RESULTS, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    ok = {(r["system"], r["run"], r["qid"]): r["success"] for r in rows}
    n = len(qids)
    summ = dict(n_questions=n, runs=complete, systems={}, mcnemar={}, boot_n=BOOT_N, boot_seed=BOOT_SEED)
    for s in SYSTEMS:
        acc = {r: sum(ok[(s, r, q)] for q in qids) for r in complete}
        wrong = {r: sum(v[(s, r, q)] == "wrong" for q in qids) for r in complete}
        summ["systems"][s] = dict(correct_plus_rightly_abstained=acc, wrong=wrong, mean=sum(acc.values()) / len(acc) / n, min=min(acc.values()) / n, max=max(acc.values()) / n)
    for r in complete:        # per run: McNemar exact on the discordant questions (final right / B wrong, and the reverse)
        b = sum(ok[("final", r, q)] and not ok[("B", r, q)] for q in qids)
        c = sum(ok[("B", r, q)] and not ok[("final", r, q)] for q in qids)
        summ["mcnemar"][r] = dict(final_only_right=b, B_only_right=c, p=binom_two_sided(min(b, c), b + c))
    rate = {(s, q): sum(ok[(s, r, q)] for r in complete) / len(complete) for s in SYSTEMS for q in qids}     # per-question success rate over the runs
    diff = [rate[("final", q)] - rate[("B", q)] for q in qids]
    rng = random.Random(BOOT_SEED)
    boots = sorted(sum(diff[rng.randrange(n)] for _ in range(n)) / n for _ in range(BOOT_N))     # paired bootstrap: resample questions, keep each question's pair
    summ["paired_bootstrap"] = dict(mean_diff=sum(diff) / n, ci95=[boots[int(0.025 * BOOT_N)], boots[int(0.975 * BOOT_N) - 1]], share_resamples_final_not_ahead=sum(b <= 0 for b in boots) / BOOT_N,
                                    questions_final_better=sum(d > 0 for d in diff), questions_B_better=sum(d < 0 for d in diff), questions_equal=sum(d == 0 for d in diff))
    json.dump(summ, open(SUMMARY, "w"), indent=1)
    for s in SYSTEMS:
        d = summ["systems"][s]
        print(f"{s:6} per run correct+rightly abstained {list(d['correct_plus_rightly_abstained'].values())} of {n}; wrong {list(d['wrong'].values())}; mean {d['mean']:.1%}, range {d['min']:.1%} to {d['max']:.1%}")
    for r, m in summ["mcnemar"].items():
        print(f"run {r}: final only right {m['final_only_right']}, B only right {m['B_only_right']}, McNemar exact p = {m['p']:.3f}")
    pb = summ["paired_bootstrap"]
    print(f"paired bootstrap over questions (mean of {len(complete)} runs): final - B = {pb['mean_diff']:+.3f}, 95% CI {pb['ci95'][0]:+.3f} to {pb['ci95'][1]:+.3f}; "
          f"better/worse/equal questions {pb['questions_final_better']}/{pb['questions_B_better']}/{pb['questions_equal']}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["answers", "judge", "table"])
    ap.add_argument("--runs", type=int, nargs="+", default=[2, 3])
    a = ap.parse_args()
    {"answers": lambda: cmd_answers(a.runs), "judge": lambda: cmd_judge(a.runs), "table": cmd_table}[a.cmd]()
