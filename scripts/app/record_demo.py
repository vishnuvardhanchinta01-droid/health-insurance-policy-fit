"""Record the 6 demo runs through the LIVE assistant (this makes LLM calls: about 25 in total, claude_cli, cached) and save full traces to eval/phase7/demo_runs.jsonl.
  PYTHONPATH=scripts .venv/bin/python scripts/app/record_demo.py
Answers use the composer mode (prompt v3). Resumable: ids already in the file are skipped. Review-queue writes are switched off so the demo does not fill the queue.
Needs LLM_MAX_CALLS high enough (the project default is 120; the Phase 8 session had it set to 0)."""
import json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "scripts" / "llm"))
import client
from app import assistant, ask

OUT = ROOT / "eval/phase7/demo_runs.jsonl"
P4 = dict(ages=[62, 60], city="Delhi", sum_insured=1_000_000)
RUNS = [
    dict(id="demo-1-clause", kind="clause question", question="Does Care Classic cover AYUSH treatment?", profile={}, policy="care_classic"),
    dict(id="demo-2-indirect", kind="indirect question", question="My mother was badly hurt in a road crash and the ambulance took her to the nearest private hospital, which her Niva Bupa ReAssure insurer had put on its blacklist. Will the insurer pay anything for her treatment there?", profile={}, policy="niva_reassure"),
    dict(id="demo-3-missing-field", kind="missing profile field (must ask back)", question="What would Niva Bupa ReAssure cost per year? We want 10 lakh cover and live in Pune.", profile={}, policy="niva_reassure"),
    dict(id="demo-4-not-stated", kind="not stated", question="What is the claim settlement ratio of Care Classic?", profile={}, policy="care_classic"),
    dict(id="demo-5-cost-comparison", kind="cost comparison (agent)", question="Compare the yearly premium of Care Classic and Niva Bupa ReAssure for us.", profile=P4, policy="all"),
    dict(id="demo-6-compare-terms", kind="compare terms across all four policies", question="Compare the pre-existing disease waiting period across all four policies.", profile={}, policy="all"),
]


def main():
    client.set_run("demo")
    assistant.queue_add = ask.queue_add = lambda *a, **k: None
    done = {json.loads(l)["id"] for l in open(OUT)} if OUT.exists() else set()
    for r in RUNS:
        if r["id"] in done:
            continue
        res = assistant.handle(r["question"], r["profile"], r["policy"], cfg={"composer": "v3"})
        rec = dict(r, recorded_at=time.strftime("%Y-%m-%dT%H:%M:%S"), cfg={**assistant.live_config(), "composer": "v3"}, result=res)
        with open(OUT, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
        print(r["id"], "->", res["kind"])


if __name__ == "__main__":
    main()
