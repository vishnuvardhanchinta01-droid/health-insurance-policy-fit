#!/usr/bin/env python3
"""Runs the 3 multi-year / break-even tasks of eval/phase8/shortlist_tasks.csv through the agent and scores them with the same programmatic scorer as the
20 tasks (score_tasks.score: every gold figure must appear in the answer, required tools called, Verifier passes; no LLM judge).
Reported separately from the 20-task result. Each task is saved to eval/phase9/shortlist_results.csv as soon as it is done; traces go to eval/phase7/traces/<task_id>.json.
  PYTHONPATH=scripts .venv/bin/python scripts/agent/score_shortlist.py
"""
import csv, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
for sub in ("agent", "llm", "verify", "report", ""):
    sys.path.insert(0, str(ROOT / "scripts" / sub))
import client
from score_tasks import score
from agent import run_agent

OUT = ROOT / "eval/phase9/shortlist_results.csv"
FIELDS = ["task_id", "kind", "success", "failures", "tool_calls", "steps", "tools", "verifier_refused", "seconds", "final", "strict_original", "after_scorer_fix", "notes"]


def main():
    client.set_run("agent_shortlist")
    tasks = list(csv.DictReader(open(ROOT / "eval/phase8/shortlist_tasks.csv", encoding="utf-8")))
    done = {r["task_id"] for r in csv.DictReader(open(OUT))} if OUT.exists() else set()
    new = not OUT.exists()
    for t in tasks:
        if t["task_id"] in done:
            continue
        try:
            r = run_agent(t["task_id"], t["question"], json.loads(t["profile_json"]))
        except client.MaxCallsReached as e:
            print("STOPPED by the call cap:", e, "| remaining:", [x["task_id"] for x in tasks if x["task_id"] not in done]); return
        fails, v = score(t, r["final"], r["tool_calls"], r["results"])
        row = dict(task_id=t["task_id"], kind=t["kind"], success=not fails, failures=";".join(fails), tool_calls=len(r["tool_calls"]), steps=r["steps"],
                   tools=" ".join(c["name"] for c in r["tool_calls"]), verifier_refused=r["refused"], seconds=r["seconds"], final=r["final"].replace("\n", " ")[:800],
                   strict_original="n/a (new task)" if t["task_id"] == "short-03b" else "", after_scorer_fix=not fails, notes="new task: short-03 plus the P4 S3 bill in the profile" if t["task_id"] == "short-03b" else "")
        with open(OUT, "a", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            if new:
                w.writeheader(); new = False
            w.writerow(row)
        done.add(t["task_id"])
        print(t["task_id"], "OK" if not fails else "FAIL " + ",".join(fails), "calls", row["tool_calls"], flush=True)
    rows = list(csv.DictReader(open(OUT)))
    print(f"shortlist: success {sum(r['success'] == 'True' for r in rows)}/{len(rows)}")


if __name__ == "__main__":
    main()
