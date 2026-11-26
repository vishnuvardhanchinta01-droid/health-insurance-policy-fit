"""Live assistant, clause questions: frozen retrieval config v2 + answer prompt through the LLM client + Verifier.
  PYTHONPATH=scripts .venv/bin/python -m app.ask --policy niva_reassure "Is there a waiting period for cataract?"
  --policy all  asks every policy. A failing Verifier result refuses the answer and prints the reasons.
Decision support on public documents, not insurance advice.
"""
import argparse
import re
import time

from app.common import DISCLAIMER, page_n_a, POLICIES, ROOT, page_of, passage_dict, queue_add, retrieve
import client
from verifier import check_answer, refuse_message

PROMPTS = {"v2": ROOT / "scripts/round2/answer_prompt_v2.md", "v3": ROOT / "scripts/app/answer_prompt_v3.md"}
NOT_STATED = "Not stated in the provided policy text"
CITE = re.compile(r"\[([A-Za-z0-9_]+:[A-Za-z0-9_]+:[^\]\s]+)\]")


def system_prompt(version):
    """The v2 prompt was written for batch files; keep rules 1-7, drop the batch-file paragraph, and reply with plain text."""
    t = PROMPTS[version].read_text(encoding="utf-8")
    t = re.sub(r"\n*Write ONE JSON file.*", "", t, flags=re.S)
    t = t.replace("in your batch file", "below")
    return t.strip() + "\n\nReply with the answer text only."


def build_user(question, ids, texts, profile=None, extra=""):
    ps = "\n\n".join(f"[{i}] {texts[i]}" for i in ids if i in texts)
    pr = ("Profile: " + "; ".join(f"{k}={v}" for k, v in profile.items() if v) + "\n\n") if profile else ""
    return f"{pr}Passages:\n{ps}\n\nQuestion: {question}{extra}"


def ask_policy(question, policy, version="v2", profile=None, rewrites=None, k=5, extra="", tool_outputs=None, log_queue=True, method=None, repair=False):
    """One policy. Returns dict(policy, ids, answer, verifier, refused, abstained, repaired, repair, trace).
    repair=True (default off): a Verifier failure gets one repair attempt by app/repair.py; the answer is replaced only if the Verifier, the critic and the figure check all pass."""
    t0 = time.time()
    queries = [question] + list(rewrites or [])
    if method in ("m1", "m3"):               # LLM query rewriting (retrieval/query_rewrite.py); sees only question, policy name, outline
        from query_rewrite import run_method
        ids = run_method(method, question, policy, k=k)
    elif len(queries) > 1:                      # multi-query fusion lives in retrieval/query_rewrite.py (Step 3)
        from query_rewrite import fuse_search
        ids = fuse_search(queries, policy, k=k)
    else:
        ids = retrieve(question, policy, k=k)
    texts = passage_dict(ids)
    sys_p, user_p = system_prompt(version), build_user(question, ids, texts, profile, extra)
    ans = client.generate(sys_p, user_p)
    v = check_answer(ans, texts, tool_outputs, question=question)
    rep = None
    if repair and not v["ok"]:                   # Verifier failures only; a passing or "not stated" answer is never repaired
        from app.repair import repair_loop
        first_answer, first_reasons = ans, v["reasons"]
        rep = repair_loop(sys_p, user_p, question, ans, v, texts, tool_outputs)
        rep.update(original_answer=first_answer, original_reasons=first_reasons)
        if rep["accepted"]:
            ans, v = rep["answer"], rep["verifier"]
    ans = page_n_a(ans)                          # after the Verifier check, so the check sees the model's own text
    abst = ans.strip().lower().startswith("not stated") or (NOT_STATED.lower() in ans.lower() and "[" not in ans)
    out = dict(policy=policy, question=question, ids=ids, answer=ans, verifier=v, refused=not v["ok"], abstained=abst, seconds=round(time.time() - t0, 1),
               repaired=bool(rep and rep["accepted"]), repair=rep,
               trace=dict(queries=queries, retrieved=ids, tool_calls=[], engine=tool_outputs or [], repair=rep))
    if log_queue and not v["ok"] and rep:        # a failed repair: the review queue gets both attempts
        queue_add("verifier_refusal", question=question, policy=policy, answer=ans, reasons=v["reasons"], repair_failed=True,
                  first_answer=rep["original_answer"], first_reasons=rep["original_reasons"], attempts=rep["attempts"], repair_error=rep["error"])
    elif log_queue and not v["ok"]:
        queue_add("verifier_refusal", question=question, policy=policy, answer=ans, reasons=v["reasons"])
    elif log_queue and abst:
        queue_add("not_stated", question=question, policy=policy, retrieved=ids)
    return out


def show(r):
    print(f"\n== {r['policy']} ==")
    if r["refused"]:
        print(refuse_message(r["verifier"]))
        return
    print(r["answer"])
    cited = list(dict.fromkeys(CITE.findall(r["answer"])))
    if cited:
        print("Cited:", "; ".join(f"{c} (p.{page_of(c)})" for c in cited))
    print("Verifier: pass")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("question")
    ap.add_argument("--policy", required=True, help="policy id or 'all'")
    ap.add_argument("--prompt", default="v2", choices=list(PROMPTS))
    a = ap.parse_args()
    client.set_run("ask")
    for p in (POLICIES if a.policy == "all" else [a.policy]):
        show(ask_policy(a.question, p, a.prompt))
    print("\n" + DISCLAIMER)
