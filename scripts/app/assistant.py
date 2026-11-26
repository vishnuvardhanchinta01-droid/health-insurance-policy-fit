"""The live assistant's router. One entry point, handle(), used by the Streamlit app, the CLI and the ladder evaluation.
  analyzer (1 LLM call)  ->  missing required field?  -> clarifying question (no answer; logged to the review queue)
                         ->  intent clause/other      -> pipeline: [rewrites] -> frozen retrieval -> composer -> Verifier
                         ->  intent cost/fit, or compare_cost -> the Step 5 agent (tools), Verifier last
                         ->  compare_terms (clause terms across policies) -> the same pipeline as clause questions, one cited answer per policy
Switches live in eval/phase7/live_config.json (rewrite: none|m1|m2|m3|m4, composer: v2|v3, paraphrase: bool (plain-language rewrite + critic, off by default; app.py turns it on), analyzer: bool, repair: bool (one repair of a Verifier failure, off by default; app/repair.py)) and are set by the adoption rules.
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "scripts" / "agent"))
import re
from app.common import NAMES, POLICIES, page_of, queue_add
from app import analyzer as AN
from app.ask import CITE, ask_policy
import client
from verifier import check_answer

CONFIG = ROOT / "eval/phase7/live_config.json"
# Default path = ladder rung R1 (HyDE retrieval m3, composer prompt v2). Composer v3 (R2) is an optional flag: with the tightened Verifier R2 has more refusals than R1 (5 vs 3 of 65).
DEFAULT = {"rewrite": "m3", "composer": "v2", "paraphrase": False, "analyzer": True, "repair": False}


def live_config():
    return {**DEFAULT, **(json.load(open(CONFIG)) if CONFIG.exists() else {})}


def paraphrase(r):
    """Optional plain-language rewrite (flag paraphrase, off by default; scripts/app/rewrite.py). The verified original stays in r["answer"]; the rewrite goes in r["rewrite"]
    and is marked ok only if the Verifier's figure check and the critic both pass on it. A 'not stated' answer gets the closest clauses instead (no model call)."""
    from app.rewrite import closest_clauses, plain_rewrite
    if r["refused"]:
        return None
    if r["abstained"]:
        return dict(ok=False, reason="not stated", closest=closest_clauses(r["ids"]), calls=0)
    return plain_rewrite(r["question"], r["answer"], r["ids"])


ALIASES = dict(tata_medicare_plus=["Tata Medicare Plus", "Tata AIG MediCare Plus"], care_classic=["Care Classic"], niva_reassure=["Niva Bupa ReAssure", "Niva Reassure", "ReAssure"], niva_aspire=["Niva Bupa Aspire", "Niva Aspire", "Aspire"])
ALL_FOUR = re.compile(r"\s*\b(?:across|in|for|between)?\s*(?:all|the)\s+(?:four|4)\s+policies", re.I)

COMPARE = re.compile(r"^compare\s+(?:the\s+)?(.+)$", re.I)
ONE_POLICY_RULE = "\n\nAnswer for this one policy only. State the value in the first sentence. Never mention any other policy."
VALUE = re.compile(r"\d|\b(?:months?|days?|years?|Rs\.?|rupees?)\b|%", re.I)


def single_policy_question(question, policy):
    """'For <name>: <question>' with the other policies' names (and 'all four policies') taken out, so the model sees one policy."""
    q = ALL_FOUR.sub("", question)
    for other, names in ALIASES.items():
        if other != policy:
            for n in names:                      # a connector before the name goes with it; else the one after it
                q = re.sub(r"(?:\s*,\s*|\s+(?:and|or)\s+)" + re.escape(n) + r"\b", " ", q, flags=re.I)
                q = re.sub(r"\b" + re.escape(n) + r"\b(?:\s*,\s*|\s+(?:and|or)\s+)?", "", q, flags=re.I)
    q = re.sub(r"\s+([?.,])", r"\1", re.sub(r"\s{2,}", " ", q)).strip()
    m = COMPARE.match(q)
    if m:                                        # a compare request becomes a plain question about one policy
        q = f"What is the {m.group(1).strip().rstrip('.?!')}?"
    return f"For {NAMES[policy]}: {q}"


def combine_table(per):
    """One row per policy: a short answer (first sentence, citations removed) and the first citation with its page."""
    rows = ["| Policy | Answer | Citation |", "|---|---|---|"]
    for r in per:
        name = NAMES.get(r["policy"], r["policy"])
        if r["refused"]:
            ans, cite = "Refused by the Verifier: " + "; ".join(r["verifier"]["reasons"]), "none"
        elif r["abstained"]:
            ans, cite = "Not stated in the provided policy text", "none"
        else:
            body = re.sub(r"^\s*Answer:\s*", "", r["answer"])
            body = re.sub(r"\s*\[[^\]]+\]", "", body)
            sents = re.split(r"(?<=[.!?])\s", body.strip())
            ans = next((x for x in sents if VALUE.search(x)), sents[0])     # first sentence with a number or unit
            ids = CITE.findall(r["answer"])
            pg = page_of(ids[0]) if ids else "?"
            cite = f"{ids[0]} ({'page n/a' if pg == '?' else 'p.' + str(pg)})" if ids else "none"
        rows.append(f"| {name} | {ans.replace('|', '/')} | {cite} |")
    return "\n".join(rows)


def handle(question, profile=None, policy_choice="all", cfg=None, analysis=None):
    """Returns dict(kind: answer|clarify|refused, text, per_policy, analysis, trace, seconds, calls)."""
    cfg = {**live_config(), **(cfg or {})}
    t0 = time.time()
    profile = profile or {}
    pols = list(POLICIES) if policy_choice in (None, "all") else [policy_choice]
    an = analysis or (AN.analyze(question, profile, pols) if cfg["analyzer"] else dict(intent="clause", cost_kind="none", policies=[], rewritten_queries=[], extracted_profile={}, follow_ups=[], missing_fields=[], clarifying_question=None))
    if an["missing_fields"]:
        queue_add("missing_field", question=question, missing=an["missing_fields"], intent=an["intent"])
        return dict(kind="clarify", text=an["clarifying_question"], analysis=an, per_policy=[], seconds=round(time.time() - t0, 1))
    use = [p for p in an["policies"] if p in pols] or pols
    merged = {**an.get("extracted_profile", {}), **{k: v for k, v in profile.items() if v not in (None, "", [], 0)}}
    if an["intent"] in ("cost", "fit") or an.get("intent_detail") == "compare_cost":
        from agent import run_agent
        ag = run_agent(f"live-{int(time.time())}", question, {**merged, "policies": use})
        return dict(kind="refused" if ag["refused"] else "answer", text=ag["final"], per_policy=[ag], analysis=an, seconds=round(time.time() - t0, 1),
                    trace=dict(tool_calls=ag["tool_calls"], engine=ag["results"], trace_path=ag.get("trace_path")))
    rewrites = an["rewritten_queries"] if cfg["rewrite"] == "analyzer" else None
    method = cfg["rewrite"] if cfg["rewrite"] in ("m1", "m3") else None
    extra = ("\n\nSuggested follow-ups (use only if a passage supports them): " + "; ".join(an["follow_ups"])) if cfg["composer"] == "v3" and an["follow_ups"] else ""
    per = []
    for p in use:
        q = single_policy_question(question, p) if len(use) > 1 else question
        r = ask_policy(q, p, version=cfg["composer"], profile=merged or None, rewrites=rewrites, extra=extra + (ONE_POLICY_RULE if len(use) > 1 else ""), method=method, repair=cfg["repair"])
        if cfg["paraphrase"]:
            r["rewrite"] = paraphrase(r)
        per.append(r)
    text = combine_table(per) if len(per) > 1 else "\n\n".join(f"[{r['policy']}]\n" + (r["answer"] if not r["refused"] else "Answer refused by the Verifier: " + "; ".join(r["verifier"]["reasons"])) for r in per)
    return dict(kind="refused" if all(r["refused"] for r in per) else "answer", text=text, per_policy=per, analysis=an, seconds=round(time.time() - t0, 1),
                trace=dict(retrieved={r["policy"]: r["ids"] for r in per}, queries=per[0]["trace"]["queries"] if per else [],
                **({"repair": {r["policy"]: dict(accepted=r["repair"]["accepted"], first_reasons=r["repair"]["original_reasons"], attempts=r["repair"]["attempts"]) for r in per if r.get("repair")}} if any(r.get("repair") for r in per) else {})))
