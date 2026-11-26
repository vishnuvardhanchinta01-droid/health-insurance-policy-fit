"""Plain-language rewrite of a VERIFIED answer (the reuse of the old `paraphrase` idea, now with numbered refs, sections, a source list and a critic).
  plain_rewrite(question, original, ids) -> dict(ok, text, sources, critic, reason, calls)
The original answer (already passed the Verifier) stays the source of truth. The rewrite is shown only if ALL of these pass; otherwise ok=False and the caller shows the original:
  1. every [n] points to a source that exists, every content line carries a ref
  2. Verifier check_answer on the rewrite, with [n] turned back into chunk ids and ONLY the cited chunks as evidence (so a figure must be in the chunk it cites)
  3. every figure of the original (outside its quoted Clause lines) is still in the rewrite: nothing silently lost
  4. the critic (app/critic.py) finds no problem
Not-stated answers are never rewritten (no call): closest_clauses() lists the top retrieved passages instead.
"""
import re

import client
from app.common import NAMES, chunks, page_n_a, page_of, passage_dict
from app.critic import critic_check
from verifier import CITE, _norm, _number_words, _words, _in_window, check_answer, figures, quoted_spans

REF = re.compile(r"\[(\d+)\]")
NOT_SAID = re.compile(r"\bnot (?:stated|said|given|listed|mentioned)\b|\bdo(?:es)? not (?:say|state|give|list|mention|specify)\b", re.I)    # a line about what the passages do NOT say has no passage to cite
PERIOD = re.compile(r"(\d+(?:\.\d+)?)\s*(?:-\s*)?(mo\s?nths?|years?|hours?|weeks?)\b", re.I)   # the Verifier checks rupees, % and days only; waiting periods are mostly months and years
HEAD = re.compile(r"^(also relevant|what to check yourself)\s*:?\s*$", re.I)

SYSTEM = """You rewrite a VERIFIED answer about a health-insurance policy for a customer with no insurance background. Use ONLY the facts in the verified answer. Add nothing, calculate nothing, and do not use outside knowledge.

Layout (plain text, no tables, no bold):
1. First, one to three short sentences that answer ONLY what the question asked. Begin with Yes or No only if the verified answer does.
2. Then, only if there are any, a line "Also relevant:" followed by "- " bullets: other conditions, limits, exceptions or waiting periods from the verified answer that apply to this benefit but are not what was asked.
3. Then, only if there are any, a line "What to check yourself:" followed by "- " bullets: things the customer has to confirm on their own side (their Policy Schedule, whether their hospital or doctor qualifies, documents, notice deadlines, their own age or plan).

Rules:
- Every sentence and every bullet ends with the ref number(s) of the source(s) it comes from, written [1] or [1] [2], using only the numbers that appear in the verified answer. Never write a policy id.
- Copy every number, percentage, number of days and rupee amount exactly as written. Keep every "not", "only", "unless", "except", "up to", "at least" and "may": they change the meaning.
- Everyday words, short sentences. Keep policy terms the customer will see on their papers (for example "Sum Insured", "Policy Schedule") and explain them in a few words if needed.
- Do not copy the "Clause:" quotes (they are shown to the customer separately). Do not mention page numbers.
Reply with the rewritten text only."""


def number_refs(answer, ids):
    """Chunk ids -> [1], [2] ... in order of first appearance. Ids not among the retrieved ids are left alone (the Verifier has already refused those)."""
    refs = []
    def sub(m):
        cid = m.group(1)
        if cid not in ids:
            return m.group(0)
        if cid not in refs:
            refs.append(cid)
        return f"[{refs.index(cid) + 1}]"
    return CITE.sub(sub, answer), refs


def _quote_for(original, cid, text):
    """Verbatim quotes the verified answer gives for this chunk: each quoted span is matched to the first cited id after it, and kept only if it really is in that chunk."""
    nt, wt = _norm(text), _words(text)
    out = []
    for span in quoted_spans(original):
        a = original.find(span)
        m = CITE.search(original, a + len(span))
        if m and m.group(1) == cid:
            nq = _norm(span).rstrip(".,;:")
            if nq in nt or _in_window(_words(span), wt):
                out.append(span.strip())
    return out


def sources(refs, original):
    ch = chunks()
    rows = []
    for n, cid in enumerate(refs, 1):
        c = ch[cid]
        title = " ".join(x for x in (c.get("clause_id"), (c.get("title") or "").strip()) if x) or cid
        rows.append(dict(n=n, chunk_id=cid, policy=NAMES.get(c["policy_id"], c["policy_id"]), title=title, page=page_of(cid), quotes=_quote_for(original, cid, c["text"]), text=c["text"].strip()))
    return rows


def closest_clauses(ids, n=3):
    """For a 'not stated' answer: titles and pages of the top retrieved passages. No model call."""
    ch, out = chunks(), []
    for cid in ids[:n]:
        c = ch.get(cid)
        if c:
            out.append(dict(chunk_id=cid, title=" ".join(x for x in (c.get("clause_id"), (c.get("title") or "").strip()) if x) or cid, page=page_of(cid), policy=NAMES.get(c["policy_id"], c["policy_id"])))
    return out


def periods(text):
    """{(number, 'month'|'year'|'hour'|'week')} written with digits or number words; OCR 'mo nths' counts as months."""
    return {(float(n), u.lower().replace(" ", "")[:2]) for n, u in PERIOD.findall(_number_words(text))}


def _gates(question, rewrite, numbered, refs, original):
    """Deterministic checks 1-3. Returns a list of reasons (empty = pass)."""
    bad = []
    used = [int(x) for x in REF.findall(rewrite)]
    if not used:
        return ["no [n] refs in the rewrite"]
    if any(n < 1 or n > len(refs) for n in used):
        bad.append("a ref number does not exist")
    for line in rewrite.splitlines():
        s = line.strip().lstrip("-• ").strip()
        if s and not HEAD.match(s) and not REF.search(s) and not NOT_SAID.search(s):
            bad.append(f"line without a ref: {s[:60]}")
    if bad:
        return bad
    back = REF.sub(lambda m: f"[{refs[int(m.group(1)) - 1]}]", rewrite)
    cited = {cid: t for cid, t in passage_dict(list(dict.fromkeys(CITE.findall(back)))).items()}
    v = check_answer(back, cited, None, question=question)
    bad += ["verifier: " + r for r in v["reasons"]]
    ev = periods("\n".join(passage_dict(list(dict.fromkeys(CITE.findall(back)))).values()) + "\n" + question)
    bad += [f"period {n:g} {u} is not in the cited passages" for n, u in sorted(periods(rewrite) - ev)]
    core = "\n".join(l for l in numbered.splitlines() if not l.strip().lower().startswith("clause:"))
    lost = figures(core) - figures(rewrite)
    bad += [f"figure {k} {val:g} of the original is missing in the rewrite" for k, val in sorted(lost)]
    bad += [f"period {n:g} {u} of the original is missing in the rewrite" for n, u in sorted(periods(core) - periods(rewrite))]
    return bad


def plain_rewrite(question, original, ids):
    """original: verified answer text. ids: the retrieved chunk ids it was made from."""
    numbered, refs = number_refs(page_n_a(original), ids)
    numbered = re.sub(r"\s*\(?page (?:n/a|\d+(?:-\d+)?)\)?", "", numbered)
    if not refs:
        return dict(ok=False, reason="the original has no citations to number", calls=0)
    out = dict(ok=False, calls=1)
    try:
        text = client.generate(SYSTEM, f"Question: {question}\n\nVerified answer (sources are numbered):\n{numbered}").strip()
    except (client.MaxCallsReached, client.LimitReached, client.LLMError) as e:
        return dict(ok=False, reason=f"rewrite call failed: {type(e).__name__}", calls=0)
    srcs = sources(refs, original)
    out.update(text=text, sources=srcs)
    bad = _gates(question, text, numbered, refs, original)
    if bad:
        return dict(out, reason="; ".join(bad[:3]), critic=None)
    cr = critic_check(question, text, {str(s["n"]): s["text"] for s in srcs}, original=numbered)
    out["calls"] += 1
    out["critic"] = cr
    if not cr["ok"]:
        why = cr["error"] or "; ".join(f"{p['kind']}: {p['why']}" for p in cr["problems"][:2])
        return dict(out, reason="critic: " + why)
    return dict(out, ok=True, reason="")
