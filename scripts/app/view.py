"""Streamlit display of one per-policy result, shared by app.py and replay_demo.py. Imports no LLM code (the replay app must stay LLM-free).
Shows the plain-language rewrite when r["rewrite"]["ok"] (Verifier figure check and critic both passed), else the original verified answer.
"""
import streamlit as st

from app.common import chunks, page_n_a, page_of
from verifier import CITE


def _original(r, original, key):
    st.write(original)
    v = r["verifier"]
    st.caption("Verifier: " + ("pass (cited passages were retrieved, quotes are verbatim, and each figure is in the passage it cites or a tool result; whether the passage supports the claim is not checked)" if v["ok"] else "fail"))
    for cid in dict.fromkeys(CITE.findall(original)):
        c = chunks().get(cid)
        if c:
            with st.expander(f"{cid} (page {page_of(cid)})"):
                st.write(c["text"])


def show_result(r, key):
    if "policy" in r:
        st.markdown(f"**{r['policy']}**")
    if r.get("refused"):
        st.error("Answer refused by the Verifier: " + "; ".join(r["verifier"]["reasons"]))
        if r.get("repair"):
            st.caption("One repair was tried and failed; both attempts are in the review queue.")
        return
    if r.get("repaired"):
        st.info("Repaired answer: the first answer failed the Verifier (" + "; ".join(r["repair"]["original_reasons"])[:300] + "). It was rewritten once; the new answer passed the Verifier, "
                "the critic and a check that none of the first answer's figures was dropped. Check the cited page yourself.")
    original = page_n_a(r.get("answer") or r.get("final") or "")
    rw = r.get("rewrite")
    if rw and rw.get("ok"):
        st.write(rw["text"])
        st.caption("Plain-language version of the verified answer; the numbers in square brackets are the sources below. Checks passed: the Verifier's figure check on the cited passages and a model critic of the same model family as the answerer (it can be wrong either way). 'Show exact wording' gives the original.")
        with st.expander("Show sources"):
            for s in rw["sources"]:
                st.markdown(f"**[{s['n']}] {s['policy']}, {s['title']}, page {s['page']}**")
                for q in s["quotes"] or []:
                    st.markdown("> " + q.replace("\n", " "))
                if not s["quotes"]:
                    st.caption("The verified answer gives no word-for-word quote from this clause; its text is below.")
                    st.write(s["text"])
        if st.toggle("Show exact wording (the original verified answer)", key=f"exact-{key}"):
            _original(r, original, key)
        return
    _original(r, original, key)
    if rw is not None:
        if rw.get("closest"):
            st.markdown("**Closest clauses I found** (they do not answer the question; check them yourself):")
            for c in rw["closest"]:
                st.markdown(f"- {c['policy']}, {c['title']}, page {c['page']}")
        elif rw.get("reason"):
            st.caption("Plain-language version not shown: " + rw["reason"][:200])
