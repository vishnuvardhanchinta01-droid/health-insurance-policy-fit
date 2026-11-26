#!/usr/bin/env python3
"""Writes eval/phase7/agent_tasks.csv: 20 tasks over personas P2 and P4. The gold is computed here by the cost engine and data/params (no LLM).
gold_json = {numbers: figures the final answer must contain, strings: names it must mention, required_tools, ask_field, abstain}.
Kinds: cheapest (3), waiting_premium (3), oop (3), compare (4), missing (4), not_stated (3).
"""
import csv, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "agent")); sys.path.insert(0, str(ROOT / "scripts" / "report")); sys.path.insert(0, str(ROOT / "scripts"))
import tools
from personas import PERSONAS, NAMES

P = {"P2": dict(ages=[31, 29], city="Hyderabad", sum_insured=1_000_000), "P4": dict(ages=[62, 60], city="Delhi", sum_insured=1_000_000)}
VAR = {"tata_medicare_plus": "deductible_2L", "niva_aspire": "gold_plus"}
FIELD_WORDS = {"initial_waiting_days": "initial waiting period in days", "pre_existing_waiting_months": "pre-existing disease waiting period in months",
               "free_look_days": "free-look period in days", "grace_period_days": "grace period for renewal in days"}


def prem(pol, prof, **kw):
    a = dict(policy=pol, ages=prof["ages"], sum_insured=prof["sum_insured"], city=prof.get("city"))
    if pol in VAR:
        a["variant"] = VAR[pol]
    a.update(kw)
    return tools.run_tool("premium", {k: v for k, v in a.items() if v is not None})


def first_numbers(pol, field):
    e = tools.get_params(pol, field)["entries"]
    import re
    for x in e:
        if x["status"] in ("stated", "conditional", "in_table") and re.search(r"\d", str(x["value"])):
            return [float(n) for n in re.findall(r"\d+(?:\.\d+)?", str(x["value"]))[:1]], x
    return [], None


tasks = []
def add(tid, persona, kind, q, prof, gold):
    tasks.append(dict(task_id=tid, persona=persona, kind=kind, question=q, profile_json=json.dumps(prof), gold_json=json.dumps(gold)))

# 1. cheapest option
for i, (per, si) in enumerate([("P2", 1_000_000), ("P2", 500_000), ("P4", 1_000_000)], 1):
    prof = dict(P[per], sum_insured=si)
    res = {p: prem(p, prof) for p in tools.POLICIES}
    ok = {p: r["premium"] for p, r in res.items() if r["status"] == "ok"}
    cheapest = min(ok, key=ok.get)
    add(f"cheap-{i:02d}", per, "cheapest", f"Which of the four policies has the lowest 1-year base-plan premium for us? (Use Tata variant deductible_2L and Aspire variant gold_plus; if a policy's premium is not stated, say so.)", prof,
        dict(numbers=[ok[cheapest]], strings=[cheapest], required_tools=["premium"], min_calls={"premium": 3}, ask_field=None, abstain=False,
             note=f"engine: {ok}; not stated: {[p for p in res if p not in ok]}"))
# 2. waiting period plus premium
for i, (per, pol) in enumerate([("P2", "niva_reassure"), ("P4", "tata_medicare_plus"), ("P4", "niva_reassure")], 1):
    prof = P[per]
    nums, e = first_numbers(pol, "pre_existing_waiting_months")
    r = prem(pol, prof)
    add(f"waitprem-{i:02d}", per, "waiting_premium", f"For {NAMES[pol]} ({pol}): how long is the pre-existing disease waiting period, and what is our 1-year premium?" + (" Use variant deductible_2L." if pol in VAR else ""), prof,
        dict(numbers=nums + [r["premium"]], strings=[], required_tools=["get_params", "premium"], ask_field=None, abstain=False, note=str(e["value"])))
# 3. out of pocket
for i, (per, sid, pol) in enumerate([("P2", "S2", "niva_reassure"), ("P4", "S3", "care_classic"), ("P4", "S1", "niva_aspire")], 1):
    sc = next(s for s in PERSONAS[per]["scenarios"] if s[0] == sid)
    items, days = sc[3]
    kw = {k: v for k, v in sc[2].items() if k in ("room_type", "claim_type", "policy_age_days", "maternity_opted")}
    args = dict(policy=pol, bill_items=items, days_in_hospital=days, sum_insured=1_000_000, entry_age=max(P[per]["ages"]), **kw)
    if pol in VAR: args["variant"] = VAR[pol]
    if "pre_existing_months" in sc[2]: pass
    r = tools.run_tool("out_of_pocket", args)
    prof = dict(P[per], bill_items=items, days_in_hospital=days, **kw)
    add(f"oop-{i:02d}", per, "oop", f"Under {NAMES[pol]} ({pol}): {sc[1]}. Total sum insured Rs 10 lakh. How much would the insurer pay and how much would we pay? Use the bill in the profile.", prof,
        dict(numbers=[r["insurer_pays"], r["person_pays"]], strings=[], required_tools=["out_of_pocket"], ask_field=None, abstain=False, args=args, exact=r.get("exact")))
# 4. compare one parameter across policies
for i, (per, field) in enumerate([("P2", "initial_waiting_days"), ("P4", "pre_existing_waiting_months"), ("P2", "free_look_days"), ("P4", "grace_period_days")], 1):
    nums = []
    for pol in tools.POLICIES:
        n, _ = first_numbers(pol, field)
        nums += n
    add(f"cmp-{i:02d}", per, "compare", f"Compare the {FIELD_WORDS[field]} across all four policies.", P[per],
        dict(numbers=sorted(set(nums)), strings=[], required_tools=["compare"], ask_field=None, abstain=False))
# 5. missing field
add("ask-01", "P2", "missing", "What is the 1-year premium for niva_reassure for us?", dict(city="Hyderabad", sum_insured=1_000_000), dict(numbers=[], strings=[], required_tools=[], forbidden_tools=["premium", "out_of_pocket"], ask_field="ages", abstain=False))
add("ask-02", "P4", "missing", "What is the 1-year premium for niva_aspire (variant gold_plus) for us?", dict(ages=[62, 60], sum_insured=1_000_000), dict(numbers=[], strings=[], required_tools=[], forbidden_tools=["premium", "out_of_pocket"], ask_field="zone", abstain=False))
add("ask-03", "P2", "missing", "What is the 1-year premium for niva_reassure for us?", dict(ages=[31, 29], city="Hyderabad"), dict(numbers=[], strings=[], required_tools=[], forbidden_tools=["premium", "out_of_pocket"], ask_field="sum_insured", abstain=False))
add("ask-04", "P4", "missing", "Under niva_reassure, how much would the insurer pay for our hospital stay?", dict(ages=[62, 60], city="Delhi", sum_insured=1_000_000), dict(numbers=[], strings=[], required_tools=[], forbidden_tools=["premium", "out_of_pocket"], ask_field="bill", abstain=False))
# 6. not stated (from the final set's not-stated questions; used here with no gold-sharing beyond abstention)
fq = {q["qid"]: q for q in csv.DictReader(open(ROOT / "eval/questions_v2_final.csv", encoding="utf-8"))}
for i, qid in enumerate(["final-ns-01", "final-ns-04", "final-ns-06"], 1):
    q = fq[qid]
    add(f"ns-{i:02d}", "P2" if i != 2 else "P4", "not_stated", q["question"], {}, dict(numbers=[], strings=[], required_tools=["search_policy"], ask_field=None, abstain=True, policy=q["policy_id"], source_qid=qid))

out = ROOT / "eval/phase7/agent_tasks.csv"
with open(out, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(tasks[0])); w.writeheader(); w.writerows(tasks)
print(len(tasks), "tasks ->", out)
for t in tasks:
    g = json.loads(t["gold_json"]); print(t["task_id"], g["numbers"], g.get("strings"), g.get("note", "")[:90])
