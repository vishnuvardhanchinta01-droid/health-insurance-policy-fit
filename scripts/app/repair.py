"""Repair loop for Verifier failures (flag `repair`, default off). Called from ask.ask_policy when the Verifier refuses a composer answer.
  repair_loop(system, user, question, original, first, texts) -> dict(accepted, answer, verifier, critic, attempts, calls, error)
What it does: the composer is called again with its own request plus its first answer and the Verifier's concrete reasons ("the quote ... is not verbatim",
"figure 5000 is not in the passage cited", "cited id ... was not retrieved"). The repaired answer is accepted only if ALL of these hold:
  1. the Verifier passes it (same check as for the first answer, on the same passages)
  2. every figure of the ORIGINAL answer is still in it (rupees, %, days, months, years; 24 months = 2 years): a repair may not "fix" a failure by deleting content
  3. the critic (app/critic.py) finds no problem in it, reading the passages it cites
Otherwise the original refusal stands and the caller puts it in the review queue with both attempts.
Limits: one repair. A second repair is made only if the first repair failed in a different way (no failure in common with the one before), never a third.
A model error or a budget stop ends the loop; nothing is accepted. Only Verifier failures are repaired: a "not stated" answer or a passing answer never reaches this module.
The critic is the same model family as the composer (see README Limitations); it is a second gate, not a proof.
"""
import re

import client
from app.critic import critic_check
from verifier import CITE, LABEL, _number_words, figures

MAX_REPAIRS = 2

HINTS = {"(a)": "cite only passage ids that are shown above",
         "(b)": "copy a quote word for word from one passage, or leave the quote out",
         "(c)": "use only figures that appear in the passages",
         "(d)": "cite at least one passage id in square brackets",
         "(e)": "a figure must be in the passage you cite in the same sentence; cite the passage that has it"}


def repair_request(user, previous, failures):
    lines = "\n".join(f"- {f}" + (f" ({HINTS[f[:3]]})" if f[:3] in HINTS else "") for f in failures)
    return (f"{user}\n\nYour previous answer was:\n{previous}\n\nThe checker rejected it. The concrete problems:\n{lines}\n\n"
            "Write the answer again and fix exactly these problems. Copy every quote word for word from one of the passages above, or leave it out. "
            "Cite only the passage ids shown above. Keep every figure and condition of your previous answer that a passage supports. "
            "If the passages do not answer the question, say so in the 'Not stated in the provided policy text' form.\n\nReply with the answer text only.")


def lost_figures(original, repaired):
    """Figures of the original answer that the repaired answer does not have (24 months and 2 years count as the same figure)."""
    new = figures(_number_words(repaired))
    out = []
    for kind, v in sorted(figures(_number_words(original))):
        if (kind, v) in new or (kind == "months" and ("years", v / 12) in new) or (kind == "years" and ("months", v * 12) in new):
            continue
        out.append((kind, v))
    return out


def _evidence(answer, texts):
    """The passages the answer cites (all of them if it cites none): the critic reads these."""
    cited = [c for c in dict.fromkeys(CITE.findall(answer)) if c in texts]
    return {c: texts[c] for c in (cited or texts)}


def _critic_failures(cr):
    if cr.get("error"):
        return [f"critic unavailable: {cr['error']}"]
    return [f"critic {p['kind']}: {p['why']} (in: {str(p.get('answer_text', ''))[:80]})" for p in cr["problems"]]


def repair_loop(system, user, question, original, first, texts, tool_outputs=None):
    """system, user: the composer's own prompts for the first answer. first: the Verifier result of `original`. texts: {chunk_id: text} the answer was made from."""
    from verifier import check_answer
    attempts, calls, last, previous = [], 0, list(first["reasons"]), original
    out = dict(accepted=False, answer=original, verifier=first, critic=None, attempts=attempts, calls=0, error=None)
    for i in range(MAX_REPAIRS):
        try:
            new = client.generate(system, repair_request(user, previous, last)).strip()
        except (client.MaxCallsReached, client.LimitReached, client.LLMError) as e:
            out["error"] = f"{type(e).__name__}: {e}"
            break
        calls += 1
        v = check_answer(new, texts, tool_outputs, question=question)
        failures = list(v["reasons"])
        failures += [f"{LABEL[k]} {val:g} of your first answer is missing" for k, val in lost_figures(original, new)]
        cr = None
        if not failures:
            cr = critic_check(question, new, _evidence(new, texts))
            calls += 1
            failures += _critic_failures(cr)
        attempts.append(dict(attempt=i + 1, answer=new, verifier_ok=v["ok"], failures=failures, critic=cr))
        if not failures:
            out.update(accepted=True, answer=new, verifier=v, critic=cr)
            break
        if cr is not None and cr.get("error"):
            out["error"] = failures[-1]
            break
        if set(failures) & set(last):          # the same failure again: a second try would repeat itself
            break
        previous, last = new, failures
    out["calls"] = calls
    return out
