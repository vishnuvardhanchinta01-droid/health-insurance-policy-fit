#!/usr/bin/env python3
"""Display tests: an out-of-pocket result that depends on Policy Schedule values must not read like an exact payout.
Standard bill B as in test_oop.py: room 30,000 + surgeon 50,000 + medicines 20,000 = 100,000; no limit applies => insurer 100,000, person 0.
Run:  .venv/bin/python tests/cost/test_display.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "cost"))
sys.path.insert(0, str(ROOT / "scripts" / "report"))
from oop import out_of_pocket
import oop_display as od

B = [{"name": "room", "amount": 30000, "category": "room_rent"},
     {"name": "surgeon", "amount": 50000, "category": "doctor_fees"},
     {"name": "medicines", "amount": 20000, "category": "medicines"}]
SCHED = {"eligible_room_rent_per_day": 10000, "copay_pct": 0, "deductible": 0}   # room 30,000 / 3 days = 10,000: within the limit
fig = lambda v: f"Rs {int(v):,}"
run = lambda pol, **kw: out_of_pocket(pol, B, 3, 400, 1_000_000, **kw)


def t_unresolved_headline_no_payout_claim():
    r = run("niva_aspire")
    h = od.headline(r, fig)
    assert not r["exact"] and "Depends on your Policy Schedule" in h
    assert "room-rent limit" in h and "co-payment" in h          # both missing values are listed
    assert "Best case, if none of these limits applies: insurer pays Rs 100,000, you pay Rs 0." in h
    assert "at most" not in h and "at least" not in h


def t_unresolved_only_best_case_numbers():
    h = od.headline(run("care_classic", entry_age=40), fig)
    nums = [w for w in h.replace(",", "").replace(".", " ").split() if w.isdigit()]
    assert nums == ["100000", "0"], nums                          # the best-case pair and nothing else


def t_exact_with_supplied_values():
    r = run("niva_aspire", schedule=SCHED)
    assert r["exact"] and r["unresolved"] == []
    h = od.headline(r, fig)
    assert h == "Result: insurer pays Rs 100,000, person pays Rs 0." and "Depends" not in h


def t_exact_supplied_values_change_numbers():
    # copay_pct is a fraction: 0.2 = 20% of 100,000 = 20,000 -> insurer 80,000, person 20,000, exact
    r = run("niva_aspire", schedule=dict(SCHED, copay_pct=0.2))
    assert r["exact"] and r["insurer_pays"] == 80000 and r["person_pays"] == 20000
    assert od.headline(r, fig) == "Result: insurer pays Rs 80,000, person pays Rs 20,000."


def t_table_cells():
    a, b, un = od.table_cells(run("niva_aspire"), fig)
    assert a == "best case Rs 100,000" and b == "best case Rs 0" and un.startswith("Depends on your Policy Schedule: ")
    a, b, un = od.table_cells(run("niva_aspire", schedule=SCHED), fig)
    assert (a, b, un) == ("Rs 100,000", "Rs 0", "none")


def t_sanity_value():
    assert od.sanity_value(run("tata_medicare_plus")).startswith("depends on Policy Schedule (")
    assert od.sanity_value(run("niva_aspire", schedule=SCHED)) == "insurer 100000.0 person 0.0 exact True"


def t_excluded_unchanged():
    r = {"status": "excluded", "person_pays": 100000, "insurer_pays": 0, "exact": True, "unresolved": []}
    assert od.headline(r, fig) == "Result: the claim is **not payable**: insurer pays Rs 0, person pays Rs 100,000."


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
