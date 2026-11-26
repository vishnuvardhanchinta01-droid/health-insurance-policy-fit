#!/usr/bin/env python3
"""Re-scores cached agent traces (eval/phase7/traces/<task_id>.json) with the fixed scorer. No LLM calls, no agent code run.
  PYTHONPATH=scripts .venv/bin/python scripts/agent/rescore_cached.py
Prints the 20-task count and the shortlist rows, before (success column of the old CSVs) and after the scorer fix."""
import csv, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
for sub in ("agent", "llm", "verify", "report", ""):
    sys.path.insert(0, str(ROOT / "scripts" / sub))
from score_tasks import score


def rescore(tasks_csv):
    out = {}
    for t in csv.DictReader(open(ROOT / tasks_csv, encoding="utf-8")):
        tr = json.load(open(ROOT / "eval/phase7/traces" / f"{t['task_id']}.json"))
        fails, _ = score(t, tr["final"], tr["tool_calls"], tr["results"])
        out[t["task_id"]] = fails
    return out


if __name__ == "__main__":
    old = {r["task_id"]: r for r in csv.DictReader(open(ROOT / "eval/phase7/agent_results_agent.csv"))}
    new = rescore("eval/phase7/agent_tasks.csv")
    print("20 tasks: before", sum(r["success"] == "True" for r in old.values()), "after", sum(not f for f in new.values()))
    for k, f in new.items():
        if (old[k]["success"] == "True") != (not f):
            print("  changed:", k, "was", old[k]["failures"] or "OK", "now", ";".join(f) or "OK")
    for k, f in rescore("eval/phase8/shortlist_tasks.csv").items():
        print(k, "now", ";".join(f) or "OK")
