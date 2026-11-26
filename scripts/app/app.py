"""Streamlit app: Ask, Reports, Review.   Run:  PYTHONPATH=scripts .venv/bin/streamlit run scripts/app/app.py
Decision support on public policy documents. It is not insurance advice.
"""
import json
import re
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from app.common import DISCLAIMER, POLICIES, QUEUE
from app import assistant, conversation
from app.view import show_result

CORRECTIONS = ROOT / "eval/phase7/review_corrections.jsonl"
CITY_HELP = "Hyderabad, Delhi, Mumbai, Bengaluru, Pune ..."
st.set_page_config(page_title="Policy-Fit Assistant", layout="wide")
st.title("Health Insurance Policy-Fit Assistant")
st.warning(DISCLAIMER + " Answers quote the policy wording; check the cited page before you rely on them.")
tab_ask, tab_rep, tab_rev = st.tabs(["Ask", "Reports", "Review"])

with tab_ask:
    c1, c2 = st.columns([1, 2])
    with c1:
        st.subheader("Your profile (optional)")
        pol = st.selectbox("Policy", ["all"] + list(POLICIES))
        ages = st.text_input("Ages of everyone to be covered (comma separated)", "")
        city = st.text_input("City", "", help=CITY_HELP)
        si = st.number_input("Sum insured (Rs)", min_value=0, value=0, step=100000)
        term = st.selectbox("Term (years)", [1, 2, 3])
        profile = {"ages": [int(a) for a in re.findall(r"\d+", ages)], "city": city.strip(), "sum_insured": int(si), "term_years": term}
    with c2:
        conv = st.session_state.setdefault("conv", conversation.new_state())
        if conv["turns"]:
            with st.expander(f"Conversation so far ({len(conv['turns'])} of the last {conversation.MAX_TURNS} turns kept)", expanded=False):
                for tn in conv["turns"]:
                    st.markdown(f"**You:** {tn['question']}" + (f"  \n_read as: {tn['standalone']}_" if tn["standalone"] != tn["question"] else ""))
                    st.markdown("**Assistant:** " + (tn["answer"][:400] + (" ..." if len(tn["answer"]) > 400 else "")))
            if st.button("New conversation"):
                st.session_state["conv"] = conversation.new_state()
                st.session_state.pop("last", None)
                st.rerun()
        hint = "Answer the question above, or ask something new" if conv.get("pending") else "For example: Is cataract surgery covered from day one?"
        q = st.text_area("Your question", height=100, placeholder=hint)
        plain = st.checkbox("Plain-language answer (extra checks; falls back to the exact verified answer)", value=True)
        if st.button("Ask", type="primary") and q.strip():
            with st.spinner("Searching the policy text, answering, checking citations, quotes and figures ..."):
                st.session_state["last"] = conversation.turn(conv, q.strip(), profile, pol, cfg={"paraphrase": plain})
                st.session_state["n_asked"] = st.session_state.get("n_asked", 0) + 1
                st.session_state["last_q"] = st.session_state["last"].get("standalone") or q.strip()
        res = st.session_state.get("last")
        if res:
            if res.get("standalone") and res["standalone"] != (conv["turns"][-1]["question"] if conv["turns"] else ""):
                st.caption("Answering: " + res["standalone"])
            if res["kind"] == "clarify":
                st.info("One more detail is needed before I can answer: " + res["text"])
            else:
                for i, r in enumerate(res["per_policy"]):
                    show_result(r, f"{st.session_state.get('n_asked', 0)}-{i}")
            with st.expander("Trace"):
                st.json({"read_as": res.get("standalone"), "followup": res.get("followup"), "carried_profile": conv["profile"], "carried_policies": conv["policies"],
                         "analysis": res["analysis"], "trace": res.get("trace"), "seconds": res["seconds"]})
            with st.form("flag"):
                note = st.text_input("Something wrong? Describe it for the review queue")
                if st.form_submit_button("Flag for human check") and note:
                    from app.common import queue_add
                    queue_add("user_flag", question=st.session_state.get("last_q"), policy=pol, answer=res["text"], note=note)
                    st.success("Added to the review queue.")

with tab_rep:
    files = sorted((ROOT / "reports").glob("P[24]__*.md"))
    pick = st.selectbox("Report", files, format_func=lambda p: p.name) if files else None
    if pick:
        st.markdown(pick.read_text(encoding="utf-8"))

with tab_rev:
    rows = [json.loads(l) for l in open(QUEUE, encoding="utf-8")] if QUEUE.exists() else []
    done = {json.loads(l)["queue_row"] for l in open(CORRECTIONS, encoding="utf-8")} if CORRECTIONS.exists() else set()
    st.write(f"{len(rows)} rows in the review queue, {len(done)} reviewed.")
    for i, r in enumerate(rows):
        label = f"#{i} [{r['reason']}] {str(r.get('question', ''))[:90]}" + ("  (reviewed)" if i in done else "")
        with st.expander(label):
            st.json(r)
            with st.form(f"rev{i}"):
                kind = st.radio("Verdict", ["correction", "this is right"], horizontal=True, key=f"k{i}")
                txt = st.text_area("Corrected answer (or a note)", key=f"t{i}")
                if st.form_submit_button("Save") and txt.strip():
                    with open(CORRECTIONS, "a", encoding="utf-8") as f:
                        f.write(json.dumps(dict(queue_row=i, kind=kind, text=txt.strip(), question=r.get("question"), policy=r.get("policy"), reason=r["reason"]), ensure_ascii=False) + "\n")
                    st.success("Saved. Run scripts/app/corrections_to_tests.py to turn corrections into test rows.")

st.divider()
rules = json.load(open(ROOT / "data/rules/dated_rules.json"))
st.caption("Rules not from the policy documents (data/rules/dated_rules.json, version " + rules["version"] + "): " +
           "; ".join(f"{r['name']} = {r['value']} (from {r['effective_from']})" for r in rules["rules"]))
