#!/usr/bin/env python3
"""Agent out_of_pocket tool carries `sum_insured_used` and `pre_existing_months` (benchmark cases c11, c12, c13, c18).
Run:  .venv/bin/python tests/agent/test_oop_tool_fields.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "agent"))
import tools


def bill(*amts):
    cats = ("room_rent", "doctor_fees", "nursing", "ot", "medicines", "other")
    return [{"name": c, "amount": a, "category": c} for c, a in zip(cats, amts)]


def oop(**kw):
    return tools.run_tool("out_of_pocket", dict(kw))


def test_schema_has_both_fields():
    props = tools.TOOLS["out_of_pocket"]["input_schema"]["properties"]
    assert "sum_insured_used" in props and "pre_existing_months" in props


def test_sum_insured_used_caps_insurer_c13():
    r = oop(policy="care_classic", bill_items=bill(3500 * 3, 120000, 15000, 40000, 70000, 55000), days_in_hospital=3, policy_age_days=400,
            sum_insured=400_000, entry_age=62, sum_insured_used=250_000)
    assert r.get("insurer_pays") == 150000 and r.get("person_pays") == 160500, r


def test_sum_insured_used_changes_result():
    kw = dict(policy="care_classic", bill_items=bill(12000, 90000, 15000, 40000, 60000, 45000), days_in_hospital=3, policy_age_days=400, sum_insured=500_000, entry_age=40, room_type="shared")
    assert oop(**kw)["insurer_pays"] != oop(**kw, sum_insured_used=400_000)["insurer_pays"] == 100000


def test_pre_existing_months_c11():
    r = oop(policy="care_classic", bill_items=bill(12000, 50000, 8000, 0, 20000, 12000), days_in_hospital=3, policy_age_days=400, sum_insured=1_000_000,
            entry_age=45, pre_existing_months=20, room_type="shared")
    assert r.get("insurer_pays") == 0 and r.get("person_pays") == 102000, r


def test_bad_value_is_an_error_not_a_crash():
    r = oop(policy="care_classic", bill_items=bill(1000), days_in_hospital=1, policy_age_days=400, sum_insured=500_000, sum_insured_used=-5)
    assert "error" in r


if __name__ == "__main__":
    fails = 0
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            try:
                f(); print("PASS", n)
            except AssertionError as e:
                fails += 1; print("FAIL", n, e)
    sys.exit(1 if fails else 0)
