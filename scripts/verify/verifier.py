"""Verifier: the last stage of the assistant, the agent and the report builder. Checks an answer against its evidence. No LLM involved.

check_answer(answer, retrieved_passages, tool_outputs) -> {"ok": bool, "reasons": [str]}
  retrieved_passages: {chunk_id: text}      tool_outputs: list of strings or JSON-able values (cost engine results, params)
  (a) every cited chunk id [policy:doc:section] is among the retrieved ids
  (b) every quoted span (text in "double quotes" of 4+ words) is a verbatim substring of a retrieved chunk (whitespace and quote style ignored)
  (c) every rupee figure, percentage and number of days, months or years in the answer appears in the tool outputs or the retrieved text (Indian digit grouping
      normalised; 24 months and 2 years count as the same figure)
  (d) an answer built from retrieved passages alone (no tool outputs) cites at least one of them, unless it abstains ("not stated ...")
  (e) a figure in a sentence that cites chunks must appear in one of the chunks that sentence cites (or in the tool outputs or the question), not merely
      somewhere in the retrieved passages; sentences without a citation fall back to (c)
A failing answer is refused: the caller prints the reasons instead of the answer.
What it does NOT check: whether a cited passage actually supports the sentence. A right figure attached to the wrong benefit inside the same chunk, or a
paraphrase that reverses the meaning without quoting, still passes (tests/verify/test_verifier.py marks these as known misses).
Normalisation (fix after the Phase 8 refusal review, eval/phase8/verifier_refusals.md):
  quotes are paired in order (a short quoted word no longer shifts the pairing and turns the text BETWEEN two quotes into a "quote");
  a quote that is not a contiguous substring still passes if its words appear in order inside one chunk with skips of at most 3 words and never over a negation or qualifier
  (not, no, never, nor, except, unless, only, excluding, other than ...), which tolerates a little column or table noise without letting a dropped 'not' through; text is NFKC-normalised (ligatures), soft hyphens dropped, spaces around "/" removed;
  number words (fifteen, thirty ...) count as digits in the evidence; "5 lakh" / "2 crore" written without a rupee sign count as rupee amounts in the evidence;
  figures the customer typed in the question (passed as `question`) are not invented figures.
"""
import json
import re
import unicodedata

CITE = re.compile(r"\[([A-Za-z0-9_]+:[A-Za-z0-9_]+:[^\]\s]+)\]")
QUOTE_MARK = re.compile(r"[\"“”]")
UNITS_W = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9}
TENS_W = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
WORDS = {**UNITS_W, **TENS_W, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
         "nineteen": 19, "hundred": 100}
WORD_RE = re.compile(r"\b(?:(" + "|".join(TENS_W) + r")[- ](" + "|".join(UNITS_W) + r")|(" + "|".join(WORDS) + r"))\b", re.I)
MAX_SKIP = 3          # at most this many chunk words may be skipped between two matched quote words
NEGATIONS = {"not", "no", "never", "nor", "neither", "except", "unless", "only", "excluding", "excluded", "other", "without", "cannot", "nothing", "none"}   # never skippable ("other" for "other than")
MONEY = re.compile(r"(?:₹|Rs\.?|INR)\s*([\d,]+(?:\.\d+)?)(?:\s*(lakh|lakhs|crore|crores))?", re.I)
PERCENT = re.compile(r"(\d+(?:\.\d+)?)\s*(?:%|per\s?cent)", re.I)
QUAL = r"(?:(?:calendar|consecutive|continuous|completed|complete|working|clear|full)\s+)?"   # "12 calendar months" is the figure 12 months
DAYS = re.compile(r"(\d+)\s*(?:-\s*)?" + QUAL + r"days?\b", re.I)
MONTHS = re.compile(r"(\d+)\s*(?:-\s*)?" + QUAL + r"months?\b", re.I)
YEARS = re.compile(r"(\d+)\s*(?:-\s*)?" + QUAL + r"years?\b", re.I)
ABSTAIN = re.compile(r"not stated|(?:does|do|did)\s*(?:not|n't)\s+(?:state|say|mention|specify)|no passage|none of the passages", re.I)
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z*•(-])|\n+")
LABEL = {"rs": "rupee figure", "pct": "percentage", "days": "number of days", "months": "number of months", "years": "number of years"}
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
    """True if the words of q appear in order in chunk_words, where each skip over chunk words (column noise, table cells) is at most MAX_SKIP words and
    skips no negation or qualifier (NEGATIONS). So a quote can never turn 'shall not be payable' into 'shall be payable' by dropping the 'not'."""
    n = len(q)
    if n < 3:
        return False
    for i, w in enumerate(chunk_words):
        if w != q[0]:
            continue
        j, k, ok = i + 1, 1, True
        while k < n and ok:
            gap = 0
            while j < len(chunk_words) and chunk_words[j] != q[k]:
                if chunk_words[j] in NEGATIONS:
                    break
                gap += 1
                j += 1
                if gap > MAX_SKIP:
                    break
            if j < len(chunk_words) and chunk_words[j] == q[k] and gap <= MAX_SKIP:
                j += 1; k += 1
            else:
                ok = False
        if ok:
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
    for m in MONTHS.finditer(text):
        out.add(("months", float(m.group(1))))
    for m in YEARS.finditer(text):
        out.add(("years", float(m.group(1))))
    return out


def _number_words(text):
    """'fifteen days' -> '15 days' so a figure written in words in the policy matches the digits in the answer."""
    def num(m):
        if m.group(1):
            return str(TENS_W[m.group(1).lower()] + UNITS_W[m.group(2).lower()])
        return str(WORDS[m.group(3).lower()])
    return WORD_RE.sub(num, text)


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


def _figure_found(kind, v, ev_figs, ev_nums, tool_nums):
    if kind == "rs":
        return ("rs", v) in ev_figs or v in ev_nums            # a bare 120000 in an engine result counts as the rupee figure 1,20,000
    if kind == "pct":
        return ("pct", v) in ev_figs or v in tool_nums or v / 100 in tool_nums     # the engine stores 0.2 for 20%
    if kind == "months":
        return ("months", v) in ev_figs or ("years", v / 12) in ev_figs or v in tool_nums
    if kind == "years":
        return ("years", v) in ev_figs or ("months", v * 12) in ev_figs or v in tool_nums
    return ("days", v) in ev_figs or v in tool_nums


def _sentences(answer):
    """Sentences / bullet lines; a piece that is only citations is joined to the sentence before it."""
    out = []
    for s in SENTENCE_SPLIT.split(answer):
        if not s.strip():
            continue
        if out and not CITE.sub("", s).strip(" .;,"):
            out[-1] += " " + s
        else:
            out.append(s)
    return out


def _figure_sets(text):
    text = _number_words(text)
    return figures(text), _all_numbers(text)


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
    if retrieved and not tool_outputs and not cited and not ABSTAIN.search(answer):
        reasons.append("(d) the answer cites no retrieved passage")
    extra = ("\n" + question) if question else ""     # figures the customer typed are not invented; they count as retrieved-text evidence, not as engine output
    tool_text = "\n".join(o if isinstance(o, str) else json.dumps(o, ensure_ascii=False) for o in (tool_outputs or []))
    ev_figs, ev_nums = _figure_sets(_evidence_text(retrieved, tool_outputs) + extra)
    tool_nums = _all_numbers(tool_text)
    seen = set()
    for sent in _sentences(answer):
        local_ids = [c for c in dict.fromkeys(CITE.findall(sent)) if c in retrieved]
        if local_ids:
            loc_figs, loc_nums = _figure_sets("\n".join(retrieved[c] for c in local_ids) + "\n" + tool_text + extra)
        for kind, v in sorted(figures(sent)):
            if (kind, v) in seen:
                continue
            if not _figure_found(kind, v, ev_figs, ev_nums, tool_nums):
                seen.add((kind, v))
                reasons.append(f"(c) {LABEL[kind]} {v:g} does not appear in the tool outputs or retrieved text")
            elif local_ids and not _figure_found(kind, v, loc_figs, loc_nums, tool_nums):
                reasons.append(f"(e) {LABEL[kind]} {v:g} is not in the passage cited in its sentence ({', '.join(local_ids)})")
    return {"ok": not reasons, "reasons": reasons}


def refuse_message(result):
    return "Answer refused by the Verifier:\n" + "\n".join("  - " + r for r in result["reasons"])
