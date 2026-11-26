"""Verifier: the last stage of the assistant, the agent and the report builder. Checks an answer against its evidence. No LLM involved.

check_answer(answer, retrieved_passages, tool_outputs) -> {"ok": bool, "reasons": [str]}
  retrieved_passages: {chunk_id: text}      tool_outputs: list of strings or JSON-able values (cost engine results, params)
  (a) every cited chunk id [policy:doc:section] is among the retrieved ids
  (b) every quoted span (text in "double quotes" of 4+ words) is a verbatim substring of a retrieved chunk (whitespace and quote style ignored)
  (c) every rupee figure, percentage and number of days in the answer appears in the tool outputs or the retrieved text (Indian digit grouping normalised)
A failing answer is refused: the caller prints the reasons instead of the answer.
Normalisation (fix after the Phase 8 refusal review, eval/phase8/verifier_refusals.md):
  quotes are paired in order (a short quoted word no longer shifts the pairing and turns the text BETWEEN two quotes into a "quote");
  a quote that is not a contiguous substring still passes if its words appear in order inside one chunk within a small window (text layers interleave table columns and
  two-column layouts), so reading-order noise is not read as an invented quote; text is NFKC-normalised (ligatures), soft hyphens dropped, spaces around "/" removed;
  number words (fifteen, thirty ...) count as digits in the evidence; "5 lakh" / "2 crore" written without a rupee sign count as rupee amounts in the evidence;
  figures the customer typed in the question (passed as `question`) are not invented figures.
"""
import json
import re
import unicodedata

CITE = re.compile(r"\[([A-Za-z0-9_]+:[A-Za-z0-9_]+:[^\]\s]+)\]")
QUOTE_MARK = re.compile(r"[\"“”]")
WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20,
         "thirty": 30, "forty": 40, "sixty": 60, "ninety": 90, "hundred": 100}
WORD_RE = re.compile(r"\b(" + "|".join(WORDS) + r")\b", re.I)
WINDOW_SLACK = 12     # a quote may be spread over its own length plus this many extra words of column noise
MONEY = re.compile(r"(?:₹|Rs\.?|INR)\s*([\d,]+(?:\.\d+)?)(?:\s*(lakh|lakhs|crore|crores))?", re.I)
PERCENT = re.compile(r"(\d+(?:\.\d+)?)\s*(?:%|per\s?cent)", re.I)
DAYS = re.compile(r"(\d+)\s*(?:-\s*)?days?\b", re.I)
UNIT = {"lakh": 100000, "lakhs": 100000, "crore": 10000000, "crores": 10000000}


def quoted_spans(answer):
    """Text between quote marks 1-2, 3-4, ... (in order). Spans under 12 characters are skipped; an unpaired last mark is ignored."""
    marks = [m.start() for m in QUOTE_MARK.finditer(answer)]
    out = []
    for a, b in zip(marks[0::2], marks[1::2]):
        span = answer[a + 1:b]
        if len(span) >= 12:
            out.append(span)
    return out


def _words(text):
    return re.findall(r"[a-z0-9]+", _norm(text))


def _in_window(q, chunk_words):
    """True if the words of q appear in order in chunk_words within len(q) + WINDOW_SLACK words (column interleaving tolerated)."""
    n = len(q)
    if n < 3:
        return False
    first = q[0]
    for i, w in enumerate(chunk_words):
        if w != first:
            continue
        j, k = i, 0
        end = min(len(chunk_words), i + n + WINDOW_SLACK)
        while j < end and k < n:
            if chunk_words[j] == q[k]:
                k += 1
            j += 1
        if k == n:
            return True
    return False


def _norm(text):
    text = unicodedata.normalize("NFKC", text).replace("\u00ad", "")
    text = re.sub(r"\s*/\s*", "/", text)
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


def _number_words(text):
    """'fifteen days' -> '15 days' so a figure written in words in the policy matches the digits in the answer."""
    return WORD_RE.sub(lambda m: str(WORDS[m.group(1).lower()]), text)


def _all_numbers(text):
    """Every plain number in the evidence, with grouping removed, to match a rupee figure written without a symbol (tool outputs are JSON)."""
    out = set()
    for m in re.finditer(r"(\d[\d,]*(?:\.\d+)?)\s*(lakh|lakhs|crore|crores)\b", text, re.I):    # '5 lakh' with no rupee sign
        try:
            out.add(_num(m.group(1)) * UNIT[m.group(2).lower()])
        except ValueError:
            pass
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


def check_answer(answer, retrieved_passages, tool_outputs=None, question=None):
    reasons = []
    retrieved = retrieved_passages or {}
    cited = CITE.findall(answer)
    for c in dict.fromkeys(cited):
        if c not in retrieved:
            reasons.append(f"(a) cited chunk {c} is not among the retrieved passages")
    norm_chunks = {k: _norm(v) for k, v in retrieved.items()}
    word_chunks = [_words(v) for v in retrieved.values()]
    for q in quoted_spans(answer):
        nq = _norm(q).rstrip(".,;:")
        if len(nq.split()) < 3:
            continue
        qw = _words(q)
        if not any(nq in t for t in norm_chunks.values()) and not any(_in_window(qw, cw) for cw in word_chunks):
            reasons.append(f"(b) quoted span is not verbatim in any retrieved chunk: \"{q[:80]}\"")
    ev = _number_words(_evidence_text(retrieved, tool_outputs))
    if question:
        ev += "\n" + question          # figures the customer typed are not invented; they count as retrieved-text evidence, not as engine output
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
