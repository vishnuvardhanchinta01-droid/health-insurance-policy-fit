#!/usr/bin/env python3
"""Agent tools multi_year_cost and break_even: known case (P4, Delhi, Rs 10 lakh, 3 years), assumptions label, invalid input, Verifier, limit.
Run:  .venv/bin/python tests/agent/test_multiyear_tools.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "agent"))
import tools
from verifier import check_answer
import agent

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append(ok)
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  {detail}"))


P4 = dict(ages=[62, 60], sum_insured=1_000_000, city="Delhi", entry_age=62)
my = lambda pol, **kw: tools.run_tool("multi_year_cost", dict(policy=pol, ages=[62, 60], years=3, sum_insured=1_000_000, city="Delhi", **kw))
LABEL = "ASSUMPTIONS:"

care, re_ = my("care_classic"), my("niva_reassure")
check("1 Care 3 years = 159,018", care.get("total") == 159018, care)
check("2 ReAssure 3 years = 215,406", re_.get("total") == 215406, re_)
be = tools.run_tool("break_even", dict(policy_a=dict(policy="care_classic"), policy_b=dict(policy="niva_reassure"), profile=P4, years=3))
check("3 single-bill break-even with Care's 20% co-payment = 281,940", be.get("single_bill_break_even", {}).get("bill") == 281940, be)
check("4 both tools always carry the assumptions label", all(r["assumptions"][0].startswith(LABEL) for r in (care, re_, be)))
ns = my("niva_reassure", prepaid_term=True)       # chart states no tenure discount: not_stated, still labelled
check("5 not_stated result (no prepaid chart) has reason, no total, label", ns["status"] == "not_stated" and ns["total"] is None and ns["assumptions"][0].startswith(LABEL), ns)
bad = [tools.run_tool("multi_year_cost", dict(policy="care_classic", ages=[62, 60], years=0, sum_insured=1_000_000, city="Delhi")),
       tools.run_tool("multi_year_cost", dict(policy="care_classic", ages=[62, 60], years=3, sum_insured=1_000_000)),
       tools.run_tool("multi_year_cost", dict(policy="care_classic", ages=[62, 60], years=3, sum_insured=1_000_000, zone="zone9")),
       tools.run_tool("multi_year_cost", dict(policy="care_classic", ages=[62], years=3, sum_insured=1_000_000, city="Delhi", extra=1)),
       tools.run_tool("break_even", dict(policy_a=dict(policy="care_classic"), policy_b=dict(policy="nope"), profile=P4)),
       tools.run_tool("break_even", dict(policy_a=dict(policy="care_classic"), policy_b=dict(policy="niva_reassure"), profile=dict(ages=[62, 60], sum_insured=1_000_000)))]
check("6 invalid input returns an error and no figure", all("error" in r and "total" not in r for r in bad), [r for r in bad if "error" not in r])
sc = dict(name="S3", bill_items=[{"name": "bill", "amount": 100000, "category": "other"}], days_in_hospital=3, policy_age_days=183, room_type="single private ac", claim_type="illness")
be3 = tools.run_tool("break_even", dict(policy_a=dict(policy="care_classic"), policy_b=dict(policy="niva_reassure"), profile=P4, years=3, scenarios=[sc]))
check("7 scenario totals: Care 179,018, ReAssure 215,406", (be3["a"]["total"], be3["b"]["total"]) == (179018, 215406), be3)
ans = "Over 3 years Care Classic costs Rs 159,018 and ReAssure Rs 215,406 in premiums (cost engine; ages rise each year, chart unchanged)."
check("8 Verifier accepts figures from these tool outputs", check_answer(ans, {}, [care, re_])["ok"])
check("9 Verifier still refuses a figure that is not in them", not check_answer("Care Classic costs Rs 160,000 over 3 years.", {}, [care, re_])["ok"])
names = {s["name"] for s in tools.tool_specs()}
check("10 both tools are registered with strict schemas; call limit stays 6", {"multi_year_cost", "break_even"} <= names and agent.MAX_CALLS == 6
      and all(t["input_schema"].get("additionalProperties") is False for t in tools.TOOLS.values()))
print(f"{sum(RESULTS)}/{len(RESULTS)} passed")
sys.exit(0 if all(RESULTS) else 1)
