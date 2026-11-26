"""Question analyzer: ONE LLM call (bulk model) that reads the question, the profile already known, the policy names and the outlines (section titles only, never passage text).
Output: {intent, policies, rewritten_queries (<=3), extracted_profile, follow_ups (<=2)}. Everything that decides what the assistant does next is computed in CODE:
  missing_fields = REQUIRED[intent] minus (fields from the form + fields the LLM extracted from the question)
  clarifying_question = a fixed template for the FIRST missing field (one question at a time, never for a field the form has, nothing medical)
Follow-ups (scripts/app/conversation.py): with `history` (the last few turns) the same single call also returns standalone_question, the new message rewritten
so it can be understood without the conversation ("what about Aspire?" -> "What is the pre-existing disease waiting period under Niva Bupa Aspire?").
With no history the prompt and schema are exactly the single-turn ones, so earlier cached calls still match.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "scripts" / "llm")); sys.path.insert(0, str(ROOT / "scripts" / "round3"))
import client
from outline import outline

POLICIES = ["tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire"]
REQUIRED = {   # fixed table; cost_kind=premium needs no bill (refinement: a pure premium question has no bill)
    ("cost", "premium"): ["ages", "zone", "sum_insured"],
    ("cost", "claim"): ["ages", "zone", "sum_insured", "bill", "room_type"],
    ("fit", None): ["ages", "zone", "sum_insured", "needs"],
    ("compare", "terms"): [],                         # comparing clause terms (waiting period, co-pay...) needs nothing from the profile
    ("compare", "cost"): ["ages", "zone", "sum_insured"],   # comparing premiums needs the same fields as a premium question
    ("clause", None): [], ("other", None): [],
}
CLARIFY = {"ages": "What are the ages of everyone who would be covered?", "zone": "Which city do you live in?", "sum_insured": "What sum insured (cover amount) are you considering?",
           "bill": "What is the hospital bill amount (and the number of days in hospital)?", "room_type": "Which room type was or will be taken (for example single private room, shared room)?",
           "needs": "What do you most need the policy to cover (for example maternity, a pre-existing condition, a room type)?",
           "policies": "Which policies would you like to compare?", "parameter": "Which feature should I compare (for example waiting period, co-payment, room rent)?"}
SCHEMA = {"type": "object", "properties": {
    "intent": {"type": "string", "enum": ["clause", "cost", "compare", "fit", "other"]},
    "cost_kind": {"type": "string", "enum": ["premium", "claim", "none"]},
    "policies": {"type": "array", "items": {"type": "string"}},
    "rewritten_queries": {"type": "array", "items": {"type": "string"}},
    "extracted_profile": {"type": "object", "properties": {"ages": {"type": "array", "items": {"type": "integer"}}, "city": {"type": "string"}, "sum_insured": {"type": "integer"},
                                                           "bill": {"type": "integer"}, "room_type": {"type": "string"}, "needs": {"type": "string"}, "parameter": {"type": "string"}}},
    "follow_ups": {"type": "array", "items": {"type": "string"}}},
    "required": ["intent", "cost_kind", "policies", "rewritten_queries", "extracted_profile", "follow_ups"]}
SYSTEM = """You are the question analyzer of a health-insurance policy assistant. You see a customer question, what is already known about them, the policy ids and each policy's outline (section titles only).
Return JSON:
- intent: clause (what does the policy say about X), cost (premium or out-of-pocket for a bill), compare (one feature across policies), fit (which policy suits a profile or need), other.
- cost_kind: premium (price of cover), claim (how much the insurer pays / I pay for a bill), none (not a cost question).
- policies: the policy ids the question is about (empty list = not specified).
- rewritten_queries: at most 3 short search queries in the policy's OWN vocabulary (use the outline words), empty for cost/compare questions.
- extracted_profile: ONLY facts the customer states in this question (ages as integers, city, sum_insured in rupees as an integer, bill in rupees, room_type, needs, parameter to compare). Leave a key out if not stated. Never infer.
- follow_ups: at most 2 useful next questions about the same policy documents. No medical advice, no questions about health details.
Do not answer the question."""
FOLLOWUP_SYSTEM = SYSTEM + """
This message may be a follow-up in a conversation; the earlier turns are shown under CONVERSATION SO FAR. Also return:
- standalone_question: the new message rewritten as one self-contained question, using the conversation only to fill in what the message leaves out (which policy, which feature, which person). Keep the customer's own wording where you can; add nothing they did not ask. If the message already stands alone, repeat it unchanged.
Base intent, policies, rewritten_queries and extracted_profile on the standalone question. extracted_profile still holds only facts the customer states in the NEW message."""
FOLLOWUP_SCHEMA = {**SCHEMA, "properties": {**SCHEMA["properties"], "standalone_question": {"type": "string"}}, "required": SCHEMA["required"] + ["standalone_question"]}


def history_text(history):
    """history: [{question, answer}] oldest first -> the CONVERSATION SO FAR block (answers cut to 300 characters)."""
    lines = []
    for h in history:
        lines.append(f"Customer: {h['question']}")
        lines.append(f"Assistant: {' '.join(str(h.get('answer') or '').split())[:300]}")
    return "\n".join(lines)


def analyze(question, profile=None, policies=None, history=None):
    policies = policies or POLICIES
    profile = profile or {}
    user = (f"QUESTION: {question}\nKNOWN PROFILE (from the form): {profile}\nPOLICY IDS: {', '.join(policies)}\n\nOUTLINES:\n" +
            "\n\n".join(f"{p}:\n" + "\n".join(outline(p)[:60]) for p in policies if p in POLICIES))
    if history:
        user = "CONVERSATION SO FAR (oldest first):\n" + history_text(history) + "\n\nNEW MESSAGE BELOW.\n" + user
        out = client.generate(FOLLOWUP_SYSTEM, user, json_schema=FOLLOWUP_SCHEMA, bulk=True)
        sq = str(out.get("standalone_question") or "").strip()
        out["standalone_question"] = sq or question
    else:
        out = client.generate(SYSTEM, user, json_schema=SCHEMA, bulk=True)
        out["standalone_question"] = question
    out["policies"] = [p for p in out.get("policies", []) if p in POLICIES]
    out["rewritten_queries"] = out.get("rewritten_queries", [])[:3]
    out["follow_ups"] = out.get("follow_ups", [])[:2]
    return resolve(out, profile)


def known_fields(profile, extracted, policies):
    k = set()
    prof = {**(extracted or {}), **{a: b for a, b in (profile or {}).items() if b not in (None, "", [], 0)}}
    if prof.get("ages"): k.add("ages")
    if prof.get("city") or prof.get("zone"): k.add("zone")
    if prof.get("sum_insured"): k.add("sum_insured")
    if prof.get("bill") or prof.get("bill_items"): k.add("bill")
    if prof.get("room_type"): k.add("room_type")
    if prof.get("needs"): k.add("needs")
    if policies or prof.get("policies"): k.add("policies")
    if prof.get("parameter"): k.add("parameter")
    return k


def resolve(out, profile):
    kind = out.get("cost_kind") if out["intent"] == "cost" else None
    if out["intent"] == "compare":     # code decides the sub-kind from the analyzer's cost_kind: a cost comparison or a comparison of clause terms
        kind = "cost" if out.get("cost_kind") in ("premium", "claim") else "terms"
        out["intent_detail"] = "compare_" + kind
        req = REQUIRED[("compare", kind)]
    else:
        req = REQUIRED[(out["intent"], kind if kind in ("premium", "claim") else ("premium" if out["intent"] == "cost" else None))]
    known = known_fields(profile, out.get("extracted_profile"), out.get("policies"))
    out["missing_fields"] = [f for f in req if f not in known]
    out["clarifying_question"] = CLARIFY[out["missing_fields"][0]] if out["missing_fields"] else None
    return out
