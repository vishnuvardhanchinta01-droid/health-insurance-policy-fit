#!/usr/bin/env python3
"""Repair loop on the known Verifier refusals of the tune split (robustness check, not an accuracy measure). Tune split only; the final set is not touched.
Inputs: eval/phase10/tune_answers.csv (runs R1 = default, V4, V4S = prompt v4 without / with sibling pieces). Every row with refused=True is re-run through app/repair.py with the
SAME prompts and passages that made it (R1: answer prompt v2; V4 and V4S: eval/phase10/answer_prompt_v4.md, a copy of the tune prompt; passages = the stored retrieved ids).
  repair   run the loop on each refused answer (resumable; stops cleanly at the call budget)           -> eval/phase10/repair_runs.jsonl
  judge    Haiku judge_v2 on the accepted repairs                                                      -> eval/phase10/judgements_repair.csv
  table    how many were recovered, how many of those the judge calls correct; writes eval/phase10/repair_check.csv and repair_summary.json (no LLM)
  PYTHONPATH=scripts LLM_PROVIDER=claude_cli LLM_MAX_CALLS=<count+budget> .venv/bin/python scripts/phase10/repair_check.py repair
"""
import argparse, csv, json, os, sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
for sub in ("retrieval", "llm", "verify", "round2", "phase7"):
    sys.path.insert(0, str(ROOT / "scripts" / sub))
import client
from app import ask as A
from app.common import passage_dict
from app.repair import repair_loop
from verifier import check_answer

OUT = ROOT / "eval/phase10"
ANS, RUNS, JIN, JUD = OUT / "tune_answers.csv", OUT / "repair_runs.jsonl", OUT / "repair_answers.csv", OUT / "judgements_repair.csv"
A.PROMPTS["v4"] = OUT / "answer_prompt_v4.md"
VERSION = {"tune_R1": "v2", "tune_V4": "v4", "tune_V4S": "v4"}
GOOD = ("correct", "rightly_abstained")
COLS = ["run", "split", "system", "batch", "opaque_id", "qid", "question", "answer", "cites", "cited_chunk_ids", "retrieved_ids", "abstained", "prompt_sha256"]


def refused_rows():
    return [r for r in csv.DictReader(open(ANS, encoding="utf-8")) if r["refused"] == "True"]


def load_runs():
    return {(r["run"], r["qid"]): r for r in map(json.loads, open(RUNS))} if RUNS.exists() else {}


def cmd_repair():
    client.set_run("repair_check")
    done = load_runs()
    for row in refused_rows():
        key = (row["run"], row["qid"])
        if key in done:
            continue
        ids = row["retrieved_ids"].split(";")
        texts = passage_dict(ids)
        first = check_answer(row["answer"], texts, None, question=row["question"])     # the stored answer, checked again with the current Verifier
        if first["ok"]:
            rec = dict(run=row["run"], qid=row["qid"], still_refused=False, note="passes the current Verifier: nothing to repair")
        else:
            try:
                res = repair_loop(A.system_prompt(VERSION[row["run"]]), A.build_user(row["question"], ids, texts), row["question"], row["answer"], first, texts)
            except client.MaxCallsReached as e:
                print("STOPPED at the call budget:", e, flush=True); sys.exit(3)
            rec = dict(run=row["run"], qid=row["qid"], still_refused=True, first_reasons=first["reasons"], accepted=res["accepted"], repaired_answer=res["answer"] if res["accepted"] else "",
                       attempts=res["attempts"], calls=res["calls"], error=res["error"])
        with open(RUNS, "a") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        done[key] = rec
        print(row["run"], row["qid"], "accepted" if rec.get("accepted") else ("not refused now" if not rec["still_refused"] else "not recovered"), flush=True)


def cmd_judge():
    os.environ.update(JUDGE_TAG="haiku", JUDGE_PROVIDER="claude_cli", JUDGE_MODEL="haiku")
    import judge_llm as JL
    JL.OUT = JUD
    client.set_run("repair_judge")
    ans = {(r["run"], r["qid"]): r for r in refused_rows()}
    rows = []
    for (run, qid), rec in load_runs().items():
        if rec.get("accepted"):
            a = ans[(run, qid)]
            rows.append(dict(run=f"repair_{run}", split="tune", system="D", batch=0, opaque_id=qid, qid=qid, question=a["question"], answer=rec["repaired_answer"], cites="", cited_chunk_ids="",
                             retrieved_ids=a["retrieved_ids"], abstained=False, prompt_sha256=""))
    with open(JIN, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS); w.writeheader(); w.writerows(rows)
    for run in sorted({r["run"] for r in rows}):
        JL.judge_run(run, str(JIN.relative_to(ROOT)), run, "eval/questions_v2.csv", "eval/neighbourhoods_v2.jsonl")
        print("judged", run, flush=True)


def cmd_table():
    runs = load_runs()
    orig = {(r["run"].replace("g_haiku_", ""), r["qid"]): r for r in csv.DictReader(open(JUD.parent / "judgements_tune.csv", encoding="utf-8"))}
    rep = {(r["run"].replace("g_haiku_", ""), r["qid"]): r for r in csv.DictReader(open(JUD, encoding="utf-8"))} if JUD.exists() else {}
    rows = []
    for (run, qid), rec in sorted(runs.items()):
        o = orig.get((run, qid), {})
        j = rep.get((f"repair_{run}", qid), {})
        rows.append(dict(run=run, qid=qid, still_refused=rec["still_refused"], accepted=rec.get("accepted", False), attempts=len(rec.get("attempts", [])), calls=rec.get("calls", 0),
                         first_reasons=" | ".join(rec.get("first_reasons", []))[:300], failures_of_last_attempt=" | ".join((rec.get("attempts") or [{"failures": []}])[-1]["failures"])[:300],
                         judge_of_refused_answer=o.get("verdict", ""), judge_of_repair=j.get("verdict", ""), unsupported_in_repair=j.get("unsupported_addition", "")))
    with open(OUT / "repair_check.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    live = [r for r in rows if r["still_refused"]]
    acc = [r for r in live if r["accepted"]]
    good = [r for r in acc if r["judge_of_repair"] in GOOD]
    c = Counter(r["judge_of_repair"] for r in acc)
    summ = dict(refused_answers=len(live), recovered=len(acc), judged_correct_or_rightly_abstained=len(good), judge_verdicts_of_recovered=dict(c),
                unsupported_flagged=sum(r["unsupported_in_repair"] == "True" for r in acc), calls=sum(r["calls"] for r in live), per_run={})
    for run in sorted({r["run"] for r in live}):
        l = [r for r in live if r["run"] == run]
        summ["per_run"][run] = dict(refused=len(l), recovered=sum(r["accepted"] for r in l), correct=sum(r["accepted"] and r["judge_of_repair"] in GOOD for r in l))
    json.dump(summ, open(OUT / "repair_summary.json", "w"), indent=1)
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["repair", "judge", "table"])
    a = ap.parse_args()
    {"repair": cmd_repair, "judge": cmd_judge, "table": cmd_table}[a.cmd]()
