"""Critic: one LLM call that reads an answer next to the policy text it cites and reports concrete problems. Runs AFTER the Verifier, on the plain-language rewrite.
  critic_check(question, answer, evidence, original=None) -> {"ok": bool, "problems": [{"kind", "answer_text", "why"}], "error": str|None}
  evidence: {label: passage text}. For a rewrite the labels are the numbers of its refs ("1", "2"); for an original answer they are chunk ids.
  original: the verified original answer (only when the answer under review is a rewrite): the critic then also looks for meaning drift.
What the Verifier cannot see and the critic can: a dropped "not" or "only", a condition moved to the wrong claim, an answer to a different question,
a claim that is not in any cited passage but contains no figure and no quote. What the critic cannot do: it is a model, so it can be wrong in both directions
(measured in eval/phase10/critic_check.md). It is therefore a second gate, never a replacement for the Verifier. Any problem it names means the rewrite is not shown.
"""
import client

KINDS = ["unsupported_claim", "changed_meaning", "dropped_condition", "wrong_reference", "off_question"]
SCHEMA = {"type": "object", "properties": {"problems": {"type": "array", "items": {"type": "object", "properties": {
    "kind": {"type": "string", "enum": KINDS}, "answer_text": {"type": "string"}, "why": {"type": "string"}}, "required": ["kind", "answer_text", "why"]}}}, "required": ["problems"]}

SYSTEM = """You are the last check before an answer about a health-insurance policy is shown to a customer. You get the QUESTION, the ANSWER UNDER REVIEW, the EVIDENCE it cites (policy passages, each with a label) and sometimes the ORIGINAL answer it was rewritten from.
Report a problem ONLY if you can point to the exact words in the answer under review that cause it. The kinds:
- unsupported_claim: a statement of fact that no cited passage supports (outside knowledge, a guess, a detail added in the rewrite).
- changed_meaning: the statement says something different from the passage or from the original (a "not", "only", "unless", "except" dropped or added; "may" turned into "will"; a limit applied to the wrong benefit; a Yes/No that the passage does not decide).
- dropped_condition: the rewrite leaves out a condition, waiting period, limit, exception or deadline that the original gave and that changes who gets what.
- wrong_reference: a numbered ref [n] is attached to a claim that passage n does not support.
- off_question: the first statement does not answer what was asked.
Rules: a simpler word for the same thing is NOT a problem. Leaving out words from the policy that change nothing is NOT a problem. Splitting the answer into "Also relevant" and "What to check yourself" sections is intended, not a problem. "Not stated" answers are fine if the passages really do not answer the question. Do not use outside knowledge about insurance. When in doubt, report nothing.
Reply with JSON: {"problems": [...]} and an empty list if you find none."""


def _user(question, answer, evidence, original):
    ev = "\n\n".join(f"[{k}] {v}" for k, v in evidence.items())
    orig = f"\n\nORIGINAL ANSWER (the rewrite must keep its meaning):\n{original}" if original else ""
    return f"QUESTION: {question}\n\nEVIDENCE:\n{ev}{orig}\n\nANSWER UNDER REVIEW:\n{answer}"


def critic_check(question, answer, evidence, original=None):
    """A failed call (budget, malformed reply) counts as NOT ok: the caller then shows the original verified answer."""
    try:
        res = client.generate(SYSTEM, _user(question, answer, evidence, original), json_schema=SCHEMA, bulk=True)
    except (client.MaxCallsReached, client.LimitReached, client.LLMError) as e:
        return dict(ok=False, problems=[], error=f"{type(e).__name__}: {e}")
    probs = [p for p in res.get("problems", []) if isinstance(p, dict) and p.get("kind") in KINDS]
    return dict(ok=not probs, problems=probs, error=None)
