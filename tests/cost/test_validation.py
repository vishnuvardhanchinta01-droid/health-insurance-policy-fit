#!/usr/bin/env python3
"""Input validation: a wrong input must raise InputError with a clear message, never return a number.
Run:  .venv/bin/python tests/cost/test_validation.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "cost"))
from oop import out_of_pocket
from premium import premium
from validate import InputError

B = [{"name": "room", "amount": 30000, "category": "room_rent"}, {"name": "other", "amount": 70000, "category": "other"}]
oop = lambda pol="niva_aspire", **kw: out_of_pocket(**dict(dict(policy=pol, bill_items=B, days_in_hospital=3, policy_age_days=400, sum_insured=1_000_000), **kw))


def raises(f, *needles):
    try:
        f()
    except InputError as e:
        assert all(n in str(e) for n in needles), f"message {e} lacks {needles}"
        return
    raise AssertionError("no InputError raised")


def t_copay_20_instead_of_0_2():
    raises(lambda: oop(schedule={"copay_pct": 20}), "copay_pct", "fraction", "0.2")


def t_copay_negative():
    raises(lambda: oop(schedule={"copay_pct": -0.1}), "copay_pct")


def t_negative_amounts():
    raises(lambda: oop(bill_items=[dict(B[0], amount=-5)]), "amount", "at least 0")
    raises(lambda: oop(sum_insured=-1), "sum_insured")
    raises(lambda: oop(schedule={"deductible": -100}), "deductible")


def t_ages_out_of_range():
    raises(lambda: oop(entry_age=121), "entry_age", "0 and 120")
    raises(lambda: premium("care_classic", ages=[30, -2], sum_insured=1_000_000, city="delhi"), "ages[1]")
    raises(lambda: premium("care_classic", ages=[130], sum_insured=1_000_000, city="delhi"), "ages[0]")


def t_negative_days():
    raises(lambda: oop(days_in_hospital=-1), "days_in_hospital")
    raises(lambda: oop(policy_age_days=-30), "policy_age_days")
    raises(lambda: oop(pre_existing_months=-1), "pre_existing_months")


def t_unknown_policy():
    raises(lambda: oop("star_health"), "unknown policy id", "tata_medicare_plus")
    raises(lambda: premium("star_health", ages=[30], sum_insured=1_000_000, city="delhi"), "unknown policy id")


def t_unknown_zone():
    raises(lambda: premium("care_classic", ages=[30], sum_insured=1_000_000, zone="zone9"), "unknown zone", "zone1")


def t_unknown_schedule_key_and_claim_type_and_variant():
    raises(lambda: oop(schedule={"copay": 0.2}), "unknown schedule key")
    raises(lambda: oop(claim_type="dental"), "claim_type")
    raises(lambda: oop("tata_medicare_plus", variant="deductible_7L"), "unknown Tata variant")


def t_non_number_and_bad_term():
    raises(lambda: oop(days_in_hospital="3"), "must be a number")
    raises(lambda: premium("care_classic", ages=[30], sum_insured=1_000_000, city="delhi", term_years=0), "term_years")


def t_valid_inputs_still_work():
    r = oop(schedule={"copay_pct": 0.2, "deductible": 0, "eligible_room_rent_per_day": 10000})
    assert r["insurer_pays"] == 80000      # 100,000 x (1 - 0.2)
    assert premium("care_classic", ages=[30], sum_insured=1_000_000, zone="zone1")["status"] in ("ok", "not_stated")


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("t_")]
    bad = 0
    for n, f in tests:
        try:
            f(); print("PASS", n)
        except AssertionError as e:
            bad += 1; print("FAIL", n, e)
    print(f"{len(tests) - bad}/{len(tests)} passed")
    sys.exit(1 if bad else 0)
