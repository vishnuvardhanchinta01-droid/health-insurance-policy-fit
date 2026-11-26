#!/usr/bin/env python3
"""Try the plain-language rewrite (rewrite.py + critic.py) on the recorded demo runs of eval/phase7/demo_runs.jsonl, and ONLY those. demo_runs.jsonl itself is not edited.
Result: eval/phase10/demo_rewrites.jsonl, one row per (demo id, per_policy index): {id, index, rewrite}. replay_demo.py shows them. Resumable (cached calls are free).
Agent answers (cost) and clarifying questions are not rewritten; a 'not stated' answer gets the closest clauses, no model call.
  PYTHONPATH=scripts .venv/bin/python scripts/phase10/try_rewrite_demos.py [--dry]"""
import argparse, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "scripts" / "llm"))
import client
from app import assistant

OUT = ROOT / "eval/phase10/demo_rewrites.jsonl"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--dry", action="store_true"); a = ap.parse_args()
    client.set_run("demo_rewrites")
    done = {(d["id"], d["index"]) for d in map(json.loads, open(OUT))} if OUT.exists() else set()
    for l in open(ROOT / "eval/phase7/demo_runs.jsonl", encoding="utf-8"):
        d = json.loads(l)
        for i, r in enumerate(d["result"].get("per_policy", [])):
            if "ids" not in r or (d["id"], i) in done:
                continue
            if a.dry:
                print(d["id"], i, "no call (not stated)" if r["abstained"] else "2 calls"); continue
            try:
                rw = assistant.paraphrase(r)
            except client.BudgetReached:
                print("BUDGET REACHED", flush=True); return
            with open(OUT, "a", encoding="utf-8") as f:
                f.write(json.dumps(dict(id=d["id"], index=i, rewrite=rw), ensure_ascii=False) + "\n")
            print(d["id"], i, "ok" if rw and rw["ok"] else "fallback: " + str((rw or {}).get("reason"))[:150], flush=True)


if __name__ == "__main__":
    main()
