"""Verifier: the last stage of the assistant, the agent and the report builder. Checks an answer against its evidence. No LLM involved.

check_answer(answer, retrieved_passages, tool_outputs) -> {"ok": bool, "reasons": [str]}
  retrieved_passages: {chunk_id: text}      tool_outputs: list of strings or JSON-able values (cost engine results, params)
  (a) every cited chunk id [policy:doc:section] is among the retrieved ids
  (b) every quoted span (text in "double quotes" of 4+ words) is a verbatim substring of a retrieved chunk (whitespace and quote style ignored)
  (c) every rupee figure, percentage and number of days in the answer appears in the tool outputs or the retrieved text (Indian digit grouping normalised)
A failing answer is refused: the caller prints the reasons instead of the answer.
"""
import json
import re

CITE = re.compile(r"\[([A-Za-z0-9_]+:[A-Za-z0-9_]+:[^\]\s]+)\]")
QUOTE = re.compile(r"[\"“]([^\"“”]{12,}?)[\"”]")
MONEY = re.compile(r"(?:₹|Rs\.?|INR)\s*([\d,]+(?:\.\d+)?)(?:\s*(lakh|lakhs|crore|crores))?", re.I)
PERCENT = re.compile(r"(\d+(?:\.\d+)?)\s*(?:%|per\s?cent)", re.I)
DAYS = re.compile(r"(\d+)\s*(?:-\s*)?days?\b", re.I)
UNIT = {"lakh": 100000, "lakhs": 100000, "crore": 10000000, "crores": 10000000}


def _norm(text):
    t = text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').replace("–", "-").replace("—", "-")
    return re.sub(r"\s+", " ", t).strip().lower()


def _num(s):
    return float(s.replace(",", ""))


def figures(text):
    """Set of ('rs'|'pct'|'days', value) found in text. Indian grouping (1,20,000) is read as 120000."""
    out = set()
    for m in MONEY.finditer(text):
        try:
            v = _num(m.group(1))
        except ValueError:
            continue
        out.add(("rs", v * UNIT.get((m.group(2) or "").lower(), 1)))
    for m in PERCENT.finditer(text):
        out.add(("pct", _num(m.group(1))))
    for m in DAYS.finditer(text):
        out.add(("days", float(m.group(1))))
    return out


def _all_numbers(text):
    """Every plain number in the evidence, with grouping removed, to match a rupee figure written without a symbol (tool outputs are JSON)."""
    out = set()
    for m in re.finditer(r"\d[\d,]*(?:\.\d+)?", text):
        try:
            out.add(_num(m.group(0)))
        except ValueError:
            pass
    return out


def _evidence_text(retrieved, tool_outputs):
    parts = [t for t in retrieved.values()]
    for o in tool_outputs or []:
        parts.append(o if isinstance(o, str) else json.dumps(o, ensure_ascii=False))
    return "\n".join(parts)


def check_answer(answer, retrieved_passages, tool_outputs=None):
    reasons = []
    retrieved = retrieved_passages or {}
    cited = CITE.findall(answer)
    for c in dict.fromkeys(cited):
        if c not in retrieved:
            reasons.append(f"(a) cited chunk {c} is not among the retrieved passages")
    norm_chunks = {k: _norm(v) for k, v in retrieved.items()}
    for q in QUOTE.findall(answer):
        nq = _norm(q).rstrip(".,;:")
        if len(nq.split()) < 3:
            continue
        if not any(nq in t for t in norm_chunks.values()):
            reasons.append(f"(b) quoted span is not verbatim in any retrieved chunk: \"{q[:80]}\"")
    ev = _evidence_text(retrieved, tool_outputs)
    tool_text = "\n".join(o if isinstance(o, str) else json.dumps(o, ensure_ascii=False) for o in (tool_outputs or []))
    ev_figs, ev_nums, tool_nums = figures(ev), _all_numbers(ev), _all_numbers(tool_text)
    for kind, v in sorted(figures(answer)):
        if kind == "rs":
            ok = ("rs", v) in ev_figs or v in ev_nums            # a bare 120000 in an engine result counts as the rupee figure 1,20,000
        elif kind == "pct":
            ok = ("pct", v) in ev_figs or v in tool_nums or v / 100 in tool_nums     # the engine stores 0.2 for 20%
        else:
            ok = ("days", v) in ev_figs or v in tool_nums
        if not ok:
            label = {"rs": "rupee figure", "pct": "percentage", "days": "number of days"}[kind]
            reasons.append(f"(c) {label} {v:g} does not appear in the tool outputs or retrieved text")
    return {"ok": not reasons, "reasons": reasons}


def refuse_message(result):
    return "Answer refused by the Verifier:\n" + "\n".join("  - " + r for r in result["reasons"])
