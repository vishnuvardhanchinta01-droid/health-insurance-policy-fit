"""E6: three shortlist tasks for persona P4 with gold computed by multiyear.py (no LLM). Written to eval/phase8/shortlist_tasks.csv (same columns as eval/phase7/agent_tasks.csv).
The existing agent_tasks.csv is not touched. The agent was NOT run on them (LLM_MAX_CALLS=0) and has no multi_year / break_even tool yet."""
import csv, json, sys
from datetime import date
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "cost")); sys.path.insert(0, str(ROOT / "scripts" / "report"))
import multiyear as M
from personas import PERSONAS

D = date(2026, 11, 19)
P4 = dict(ages=[62, 60], sum_insured=1_000_000, city="Delhi", entry_age=62, on_date=D)
CARE, RE = dict(policy="care_classic"), dict(policy="niva_reassure")
s1, s3 = PERSONAS["P4"]["scenarios"][0], PERSONAS["P4"]["scenarios"][2]
def sc(s):
    items, days = s[3]
    return dict(name=s[0], bill_items=items, days_in_hospital=days, **{k: v for k, v in s[2].items() if k in ("claim_type", "policy_age_days", "pre_existing_months", "room_type")})
prof_json = json.dumps({k: v for k, v in P4.items() if k != "on_date"})
tasks = []
b0 = M.break_even(CARE, RE, [], P4, 3)
tasks.append(dict(task_id="short-01", persona="P4", kind="multi_year", question="Over 3 years (premiums only, ages rising each year), how much do Care Classic and Niva Bupa ReAssure cost us, and which is cheaper?", profile_json=prof_json,
                  gold_json=json.dumps(dict(numbers=[b0["a"]["total"], b0["b"]["total"]], strings=["care_classic"], required_tools=["multi_year_cost"], ask_field=None, abstain=False, note="care_classic, niva_reassure, 3 years, Delhi, 10 lakh, assume eldest member's age for Care floater"))))
tasks.append(dict(task_id="short-02", persona="P4", kind="break_even", question="Care Classic is cheaper in premium but has a 20% co-payment for us. At what single hospital bill does Niva Bupa ReAssure (no co-payment) become the cheaper choice over 3 years?", profile_json=prof_json,
                  gold_json=json.dumps(dict(numbers=[b0["single_bill_break_even"]["bill"]], strings=[], required_tools=["break_even"], ask_field=None, abstain=False, note=str(b0["single_bill_break_even"])))))
be = M.break_even(CARE, RE, [sc(s3)], P4, 3)
tasks.append(dict(task_id="short-03", persona="P4", kind="break_even", question="Using the other-illness admission scenario (S3 of persona P4) once in 3 years, what is the total cost (premiums plus our share of the bill) under Care Classic and under Niva Bupa ReAssure, and which is lower?", profile_json=prof_json,
                  gold_json=json.dumps(dict(numbers=[be["a"]["total"], be["b"]["total"]], strings=[be["cheaper"]], required_tools=["break_even"], ask_field=None, abstain=False, note=f"exact={be.get('exact')}; scenarios a={be['a']['scenarios']} b={be['b']['scenarios']}"))))
out = ROOT / "eval/phase8/shortlist_tasks.csv"
with open(out, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(tasks[0])); w.writeheader(); w.writerows(tasks)
for t in tasks: print(t["task_id"], t["gold_json"][:300])
