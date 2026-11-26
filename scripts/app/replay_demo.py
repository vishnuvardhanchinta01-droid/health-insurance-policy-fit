"""Replay the recorded demo runs in Streamlit with NO LLM calls (it imports neither the client nor the assistant).
  PYTHONPATH=scripts .venv/bin/streamlit run scripts/app/replay_demo.py
Reads eval/phase7/demo_runs.jsonl (made by scripts/app/record_demo.py); env REPLAY_FILE overrides the path (used by the test).
Decision support on public policy documents. It is not insurance advice."""
import json
import os
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from app.common import DISCLAIMER
from app.view import show_result

FILE = Path(os.environ.get("REPLAY_FILE") or ROOT / "eval/phase7/demo_runs.jsonl")
REWRITE_FILE = Path(os.environ.get("REWRITE_FILE") or ROOT / "eval/phase10/demo_rewrites.jsonl")
REWRITES = {(d["id"], d["index"]): d["rewrite"] for d in map(json.loads, open(REWRITE_FILE, encoding="utf-8"))} if REWRITE_FILE.exists() else {}
st.set_page_config(page_title="Policy-Fit Assistant (recorded run)", layout="wide")
st.title("Health Insurance Policy-Fit Assistant")
st.warning(DISCLAIMER + " Answers quote the policy wording; check the cited page before you rely on them.")
runs = [json.loads(l) for l in open(FILE, encoding="utf-8")] if FILE.exists() else []
if not runs:
    st.error(f"No recorded runs found at {FILE}. Record them first: PYTHONPATH=scripts .venv/bin/python scripts/app/record_demo.py")
    st.stop()
pick = st.selectbox("Recorded question", runs, format_func=lambda r: f"{r['kind']}: {r['question'][:80]}")
res = pick["result"]
st.info(f"RECORDED RUN: nothing below was generated now, no LLM was called. Recorded {pick['recorded_at']}; settings {pick['cfg']}.")
st.subheader("Question")
st.write(pick["question"])
if pick.get("profile"):
    st.caption(f"Profile given: {pick['profile']}; policy choice: {pick['policy']}")
if res["kind"] == "clarify":
    st.info("One more detail is needed before I can answer: " + res["text"])
else:
    for i, r in enumerate(res["per_policy"]):
        if (pick["id"], i) in REWRITES:
            r = dict(r, rewrite=REWRITES[(pick["id"], i)])        # recorded plain-language rewrite (scripts/phase10/try_rewrite_demos.py); nothing is generated now
        show_result(r, f"{pick['id']}-{i}")
with st.expander("Full trace (as recorded)"):
    st.json({"analysis": res.get("analysis"), "trace": res.get("trace"), "seconds": res.get("seconds")})
