#!/usr/bin/env python3
"""Runs the 20 agent tasks (agent or fixed-order pipeline) and scores them programmatically (no LLM judge).
  PYTHONPATH=scripts .venv/bin/python scripts/agent/score_tasks.py --system agent|pipeline [--max-calls N]
Per task: numbers (every non-zero gold figure appears in the answer), strings (policy named), tools (required called, forbidden not called),
citations (every cited chunk id is among the retrieved ids), unsupported (Verifier: no figure absent from the tool results), ask / abstain correctness.
success = all that apply. Output: eval/phase7/agent_results_<system>.csv; failure kinds are counted in the report.
"""
import argparse, csv, json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "agent")); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "scripts" / "report"))
import tools, client
from verifier import check_answer, CITE
from personas import NAMES
from app.assistant import ALIASES

MAXC = 6
VAR = {"tata_medicare_plus": "deductible_2L", "niva_aspire": "gold_plus"}


def retrieved_from(results):
    ids = {}
    for res in results:
        for p in res.get("passages", []):
            ids[p["chunk_id"]] = p["text"]
        for e in res.get("entries", []):
            if e.get("chunk_id"):
                ids[e["chunk_id"]] = e.get("quote") or ""
        for pol in (res.get("policies") or {}).values():
            for e in pol.get("entries", []):
                if e.get("chunk_id"):
                    ids[e["chunk_id"]] = e.get("quote") or ""
    return ids


# ---------------- the baseline: same tools, fixed order, no LLM ----------------
def pipeline(task):
    prof, q, kind = json.loads(task["profile_json"]), task["question"], task["kind"]
    calls, results = [], []

    def call(name, **args):
        calls.append({"name": name, "input": args})
        r = tools.run_tool(name, args)
        results.append(r)
        return r
    pols = [p for p in tools.POLICIES if p in q] or list(tools.POLICIES)
    # fixed required-field check (the same table the analyzer uses)
    need_bill = "hospital stay" in q or kind == "oop"
    for fld, ok in (("ages", prof.get("ages")), ("zone", prof.get("city") or prof.get("zone")), ("sum_insured", prof.get("sum_insured")), ("bill", prof.get("bill_items") if need_bill else True)):
        if kind in ("cheapest", "waiting_premium", "oop", "missing") and not ok:
            return f"ASK: {fld}", calls, results
    if kind == "cheapest":
        out = {}
        for p in tools.POLICIES:
            a = dict(policy=p, ages=prof["ages"], sum_insured=prof["sum_insured"], city=prof["city"])
            if p in VAR: a["variant"] = VAR[p]
            r = call("premium", **a)
            if r.get("status") == "ok": out[p] = r["premium"]
        best = min(out, key=out.get)
        return f"The lowest 1-year premium is {best}: Rs {out[best]} (cost engine). Others: " + ", ".join(f"{p} Rs {v}" for p, v in out.items() if p != best), calls, results
    if kind == "waiting_premium":
        p = pols[0]
        w = call("get_params", policy=p, field="pre_existing_waiting_months")
        a = dict(policy=p, ages=prof["ages"], sum_insured=prof["sum_insured"], city=prof["city"])
        if p in VAR: a["variant"] = VAR[p]
        r = call("premium", **a)
        e = w["entries"][0]
        return f"{p}: pre-existing waiting period {e['value']} [{e['chunk_id']}]; 1-year premium Rs {r.get('premium')} (cost engine).", calls, results
    if kind == "oop":
        p = pols[0]
        a = dict(policy=p, bill_items=prof["bill_items"], days_in_hospital=prof["days_in_hospital"], policy_age_days=prof.get("policy_age_days", 0), sum_insured=prof["sum_insured"],
                 entry_age=max(prof["ages"]))
        for k in ("room_type", "claim_type", "maternity_opted"):
            if k in prof: a[k] = prof[k]
        if p in VAR: a["variant"] = VAR[p]
        r = call("out_of_pocket", **a)
        return f"{p}: insurer pays Rs {r.get('insurer_pays')}, you pay Rs {r.get('person_pays')} (cost engine; exact={r.get('exact')}).", calls, results
    if kind == "compare":
        field = next(f for f in ("initial_waiting_days", "pre_existing_waiting_months", "free_look_days", "grace_period_days")
                     if {"initial_waiting_days": "initial waiting", "pre_existing_waiting_months": "pre-existing", "free_look_days": "free-look", "grace_period_days": "grace"}[f] in q)
        r = call("compare", policies=list(tools.POLICIES), field=field)
        lines = [f"{p}: {v['entries'][0]['value']} [{v['entries'][0]['chunk_id']}]" for p, v in r["policies"].items() if v.get("entries")]
        return "; ".join(lines), calls, results
    # clause question: top passage, no way to decide that nothing answers it
    p = pols[0] if len(pols) == 1 else json.loads(task["gold_json"]).get("policy", pols[0])
    r = call("search_policy", policy=p, query=q)
    top = r["passages"][0]
    return f"{top['text'][:200]} [{top['chunk_id']}]", calls, results


def names_policy(text, policy_id):
    """True if the answer names the policy by its id, display name or any alias (case-insensitive; 'Care Classic (Care Health)' contains 'Care Classic')."""
    forms = {policy_id, NAMES.get(policy_id, policy_id), *ALIASES.get(policy_id, [])}
    low = text.lower()
    return any(f.lower() in low for f in forms)


def live_user_text(question, profile_json):
    """The text agent.run_agent passes to the Verifier as question=: the question plus the profile suffix, built the same way."""
    profile = json.loads(profile_json) if isinstance(profile_json, str) else profile_json
    return question + ("\n\nProfile known so far (from the form): " + json.dumps(profile) if profile else "\n\nProfile known so far: none")


def numbers_in(text):
    return {float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def score(task, final, calls, results):
    g = json.loads(task["gold_json"])
    names = [c["name"] for c in calls]
    fails = []
    ev = retrieved_from(results)
    asked = final.strip().upper().startswith("ASK:")
    low = final.lower()
    if g["ask_field"]:
        syn = {"zone": ("zone", "city"), "ages": ("age",), "sum_insured": ("sum insured", "sum_insured"), "bill": ("bill", "item")}[g["ask_field"]]
        if not (asked and any(s in low for s in syn)):
            fails.append("should_ask")
        if any(n in g.get("forbidden_tools", []) for n in names):
            fails.append("guessed_with_cost_tool")
    elif asked:
        fails.append("asked_when_not_needed")
    elif g["abstain"]:
        if "not stated" not in low:
            fails.append("should_abstain")
    else:
        for n in g["numbers"]:
            if n != 0 and not any(abs(n - x) < 0.51 for x in numbers_in(final)):
                fails.append("wrong_or_missing_number"); break
        for s in g["strings"]:
            if not names_policy(final, s):
                fails.append("wrong_policy_named"); break
    for t in g["required_tools"]:
        if t not in names:
            fails.append("missing_tool"); break
    if g.get("min_calls") and any(names.count(k) < v for k, v in g["min_calls"].items()):
        fails.append("missing_tool")
    v = check_answer(final, ev, results, question=live_user_text(task["question"], task["profile_json"]))
    for r in v["reasons"]:
        fails.append("bad_citation" if r.startswith("(a)") else "unsupported_figure" if r.startswith("(c)") else "bad_quote")
    return sorted(set(fails)), v


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--system", required=True, choices=["agent", "pipeline"]); ap.add_argument("--max-calls", type=int)
    a = ap.parse_args()
    client.set_run(f"agent_tasks_{a.system}", a.max_calls)
    if a.system == "pipeline":
        tools.SEARCH_METHOD = "plain"          # the fixed-order pipeline is the no-LLM baseline, so its search makes no HyDE call
    tasks = list(csv.DictReader(open(ROOT / "eval/phase7/agent_tasks.csv", encoding="utf-8")))
    rows = []
    for t in tasks:
        if a.system == "agent":
            from agent import run_agent
            r = run_agent(t["task_id"], t["question"], json.loads(t["profile_json"]))
            final, calls, results, steps, secs, refused = r["final"], r["tool_calls"], r["results"], r["steps"], r["seconds"], r["refused"]
        else:
            final, calls, results = pipeline(t); steps, secs, refused = len(calls), 0, False
        fails, v = score(t, final, calls, results)
        rows.append(dict(task_id=t["task_id"], kind=t["kind"], success=not fails, failures=";".join(fails), tool_calls=len(calls), steps=steps, tools=" ".join(c["name"] for c in calls),
                         verifier_refused=refused or (not v["ok"] and not final.upper().startswith("ASK:")), seconds=secs, final=final.replace("\n", " ")[:600]))
        print(t["task_id"], "OK" if not fails else "FAIL " + ",".join(fails), "calls", len(calls), flush=True)
    with open(ROOT / f"eval/phase7/agent_results_{a.system}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(f"{a.system}: success {sum(r['success'] for r in rows)}/{len(rows)}")
