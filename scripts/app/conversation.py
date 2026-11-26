"""Multi-turn layer over assistant.handle(): follow-up questions and clarifying answers. Plain code except the one analyzer call per new message.

Conversation keeps (in the Streamlit session, or any dict-like store):
  turns     the last MAX_TURNS turns: {question (as typed), standalone (as answered), kind, answer, policies}
  profile   facts carried forward: what the customer typed in earlier messages, plus clarifying answers (the form always wins over it)
  policies  the policies the last answer was about, used when a follow-up names none
  pending   a clarifying question waiting for its answer: {question, analysis, missing}

turn(message, form_profile, policy_choice):
  1. A clarifying question is pending and the message reads as its answer (code parses the missing field(s) out of it, no LLM):
     the field goes into the profile and the ORIGINAL question is resolved again with the stored analysis (no new analyzer call) and answered,
     or the next missing field is asked.
  2. Otherwise the message is new: the analyzer gets the last turns and returns a standalone question in the same call;
     code fills in the policies (carried forward when the message names none and the policy selector is on "all") and the profile,
     and assistant.handle() answers the standalone question.
"""
import re

from app import analyzer as AN
from app import assistant

MAX_TURNS = 5          # turns kept; the analyzer sees the last HISTORY_TURNS of them
HISTORY_TURNS = 3
CARRY = ("ages", "city", "zone", "sum_insured", "bill", "room_type", "needs", "days_in_hospital")
MONEY = re.compile(r"(?:₹|rs\.?|inr)?\s*(\d[\d,]*(?:\.\d+)?)\s*(lakhs?|lacs?|l\b|crores?|cr\b|k\b)?", re.I)
UNIT = {"lakh": 100_000, "lakhs": 100_000, "lac": 100_000, "lacs": 100_000, "l": 100_000, "crore": 10_000_000, "crores": 10_000_000, "cr": 10_000_000, "k": 1000}
DAYS = re.compile(r"(\d{1,3})\s*(?:days?|nights?)\b", re.I)
CITY_LEAD = re.compile(r"^(?:i\s+(?:live|stay)\s+in|we\s+(?:live|stay)\s+in|living\s+in|based\s+in|in|at|from|city\s*(?:is|:)?)\s+", re.I)
NOT_AN_ANSWER = re.compile(r"\?\s*$|^(?:what|which|how|is|are|does|do|can|will|why|when|compare|tell)\b", re.I)


def new_state():
    return {"turns": [], "profile": {}, "policies": [], "pending": None}


def _money(text):
    """All rupee amounts in the text (10 lakh, Rs 5,00,000, 1 crore, 50k, 1000000), with the spans they cover."""
    out = []
    for m in MONEY.finditer(text):
        raw, unit = m.group(1), (m.group(2) or "").lower()
        try:
            v = float(raw.replace(",", ""))
        except ValueError:
            continue
        mult = UNIT.get(unit, 1)
        if mult == 1 and v < 10_000:          # a bare small number is an age or a day count, not money
            continue
        out.append((int(v * mult), m.span()))
    return out


def parse_answer(text, missing):
    """The missing profile fields found in a clarifying answer, as a dict (empty if none). Code only, no LLM."""
    text = text.strip()
    if not text or NOT_AN_ANSWER.search(text):
        return {}
    found, rest = {}, text
    money = _money(text)
    for v, (a, b) in money:
        rest = rest[:a] + " " * (b - a) + rest[b:]
    days = DAYS.search(rest)
    if days:
        rest = rest[:days.start()] + " " * (days.end() - days.start()) + rest[days.end():]
    if "sum_insured" in missing and money:
        found["sum_insured"] = money[0][0]
        money = money[1:] if "bill" in missing else money
    if "bill" in missing and money:
        found["bill"] = money[0][0]
        if days:
            found["days_in_hospital"] = int(days.group(1))
    if "ages" in missing:
        ages = [int(a) for a in re.findall(r"\b(\d{1,3})\b", rest) if 0 < int(a) <= 110]
        if ages:
            found["ages"] = ages
    words = [w for w in re.split(r"[,;]|\band\b", rest) if w.strip() and not re.search(r"\d", w)]
    if "zone" in missing and words:
        city = CITY_LEAD.sub("", words[0].strip()).strip(" .")
        if city and len(city.split()) <= 3:
            found["city"] = city.title()
    for f in ("room_type", "needs", "parameter"):
        if f in missing and not re.search(r"\d", text) and len(text.split()) <= 12:
            found[f] = text.strip(" .")
    if "policies" in missing:
        pols = [p for p, names in assistant.ALIASES.items() if any(n.lower() in text.lower() for n in names)]
        if pols:
            found["policies"] = pols
    return found


def _profile(state, form_profile):
    """Carried facts, then the form on top (a value typed in the form always wins)."""
    form = {k: v for k, v in (form_profile or {}).items() if v not in (None, "", [], 0)}
    return {**state["profile"], **form}


def _remember(state, message, standalone, res, policies):
    state["turns"].append(dict(question=message, standalone=standalone, kind=res["kind"], answer=res.get("text") or "", policies=policies))
    state["turns"] = state["turns"][-MAX_TURNS:]
    if res["kind"] != "clarify" and policies:
        state["policies"] = policies


def _used_policies(res, fallback):
    pols = [r["policy"] for r in res.get("per_policy", []) if isinstance(r, dict) and r.get("policy")]
    return pols or fallback


def turn(state, message, form_profile=None, policy_choice="all", cfg=None):
    """One customer message -> the assistant's result dict (as from assistant.handle), plus `standalone` and `followup` (how the message was read)."""
    message = message.strip()
    pending = state.get("pending")
    if pending:
        found = parse_answer(message, pending["missing"])
        if found:                                           # a clarifying answer: re-run the original question
            for k, v in found.items():
                if k != "policies":
                    state["profile"][k] = v
            an = dict(pending["analysis"])
            if found.get("policies"):
                an["policies"] = found["policies"]
            profile = _profile(state, form_profile)
            an = AN.resolve(an, profile)
            original = pending["question"]
            state["pending"] = None
            res = assistant.handle(original, profile, policy_choice, cfg=cfg, analysis=an)
            if res["kind"] == "clarify":
                state["pending"] = dict(question=original, analysis=an, missing=an["missing_fields"])
            _remember(state, message, original, res, _used_policies(res, an.get("policies") or []))
            return {**res, "standalone": original, "followup": "clarify_answer"}
        state["pending"] = None                             # the customer asked something else instead

    history = [dict(question=t["standalone"], answer=t["answer"]) for t in state["turns"] if t["kind"] != "clarify"][-HISTORY_TURNS:]
    profile = _profile(state, form_profile)
    pols_all = list(AN.POLICIES) if policy_choice in (None, "all") else [policy_choice]
    an = AN.analyze(message, profile, pols_all, history=history or None)
    standalone = an.get("standalone_question") or message
    carried = False
    if not an["policies"] and policy_choice in (None, "all") and state["policies"] and history and not _names_a_policy(message):
        an["policies"] = list(state["policies"])           # "and the co-payment?" stays on the policy just discussed
        carried = True
    for k, v in (an.get("extracted_profile") or {}).items():
        if k in CARRY and v not in (None, "", [], 0):
            state["profile"][k] = v
    profile = _profile(state, form_profile)
    an = AN.resolve(an, profile)                            # missing fields recomputed with the carried profile
    res = assistant.handle(standalone, profile, policy_choice, cfg=cfg, analysis=an)
    if res["kind"] == "clarify":
        state["pending"] = dict(question=standalone, analysis=an, missing=an["missing_fields"])
    _remember(state, message, standalone, res, _used_policies(res, an.get("policies") or []))
    return {**res, "standalone": standalone, "followup": ("carried_policy" if carried else "rewritten") if history and standalone != message or carried else "new"}


def _names_a_policy(text):
    t = text.lower()
    return any(n.lower() in t for names in assistant.ALIASES.values() for n in names) or bool(re.search(r"\b(?:all|four|4|every|each)\s+polic", t))
