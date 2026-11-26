#!/usr/bin/env python3
"""Tests for limits that come from the CIS summary (data/params/corrections_cis_phase456.json). Arithmetic in the comments.
Bill B (3 nights): room 30,000 (10,000/day) + surgeon 50,000 + medicines 20,000 = 100,000; associated medical expenses (room + doctors) = 80,000.
Run:  .venv/bin/python tests/cost/test_cis.py"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "cost"))
from oop import out_of_pocket
import rules_config as rc

B = [{"name": "room", "amount": 30000, "category": "room_rent"},
     {"name": "surgeon", "amount": 50000, "category": "doctor_fees"},
     {"name": "medicines", "amount": 20000, "category": "medicines"}]
run = lambda pol, si=1_000_000, **kw: out_of_pocket(pol, B, 3, 400, si, **kw)
step = lambda r, rule: next(s for s in r["steps"] if s["rule"] == rule)


def t_care_10L_single_private_ac_within_limit():
    r = run("care_classic", entry_age=40, room_type="Single Private A/C")
    assert r["exact"] and r["insurer_pays"] == 100000 and r["person_pays"] == 0
    s = step(r, "room rent")
    assert s["status"] == "within limit" and s["clause"]["chunk_id"] == "care_classic:cis:all~11" and s["clause"]["page"] == 9


def t_care_10L_suite_unresolved():
    r = run("care_classic", entry_age=40, room_type="suite")
    assert not r["exact"] and any("above a Single Private A/C Room" in u for u in r["unresolved"])


def t_care_10L_room_not_given_unresolved():
    r = run("care_classic", entry_age=40)
    assert not r["exact"] and any("room category taken is not given" in u for u in r["unresolved"])


def t_care_3L_one_percent_per_day():
    # 1% of 300,000 = 3,000/day; room 10,000/day -> cut = 80,000 * (1 - 3,000/10,000) = 56,000; insurer 100,000 - 56,000 = 44,000
    r = run("care_classic", si=300_000, entry_age=40)
    assert r["exact"] and r["insurer_pays"] == 44000 and r["person_pays"] == 56000
    assert "from the CIS summary" in step(r, "room rent")["why"]


def t_care_3L_within_one_percent():
    # 1% of 1,000,000 would be 10,000/day, but the rule is for SI < 5 lakh; use SI 450,000 -> 4,500/day; room 4,000/day is within it
    items = [dict(B[0], amount=12000)] + B[1:]            # room 12,000 / 3 days = 4,000/day; total 82,000
    r = out_of_pocket("care_classic", items, 3, 400, 450_000, entry_age=40)
    assert r["exact"] and r["insurer_pays"] == 82000 and step(r, "room rent")["status"] == "within limit"


def t_care_schedule_value_wins_over_cis():
    # the caller's own schedule limit (5,000/day) replaces the CIS 1% (3,000/day at SI 300,000): cut = 80,000 * (1 - 5,000/10,000) = 40,000 -> 60,000
    r = run("care_classic", si=300_000, entry_age=40, schedule={"eligible_room_rent_per_day": 5000})
    assert r["insurer_pays"] == 60000 and "CIS" not in step(r, "room rent")["why"]


def t_reassure_no_copay_no_deductible_from_cis():
    r = run("niva_reassure")
    assert step(r, "co-payment")["status"] == "not applicable" and step(r, "co-payment")["clause"]["chunk_id"] == "niva_reassure:cis:all~8"
    assert step(r, "deductible")["status"] == "not applicable"
    assert not any(u.startswith("co-payment") for u in r["unresolved"])      # room rent is still unresolved for ReAssure, so not exact
    assert not r["exact"]


def t_reassure_schedule_copay_overrides_cis():
    # schedule says 10% -> insurer 100,000 * 0.9 = 90,000
    r = run("niva_reassure", schedule={"copay_pct": 0.10})
    assert step(r, "co-payment")["status"] == "applied" and r["insurer_pays"] == 90000


def t_tata_and_aspire_unchanged_by_cis():
    assert any(u.startswith("co-payment") for u in run("tata_medicare_plus", variant="deductible_2L")["unresolved"])
    assert any(u.startswith("room-rent limit") for u in run("niva_aspire")["unresolved"])      # the Aspire CIS has another UIN: not used


def t_cis_quotes_verbatim():
    chunks = {}
    for p in ("care_classic", "niva_reassure"):
        for l in open(ROOT / f"data/parsed/chunks/{p}_cis.jsonl", encoding="utf-8"):
            c = json.loads(l); chunks[c["chunk_id"]] = re.sub(r"\\s+", " ", c["text"])
    norm = lambda t: re.sub(r"\s+", " ", t)
    cr = rc.CIS_ROOM["care_classic"]
    for cid, q in [(cr["chunk_id"], cr["quote_below"]), (cr["chunk_id"], cr["quote_above"])] + [(v["chunk_id"], v["quote"]) for v in list(rc.CIS_NO_COPAY.values()) + list(rc.CIS_NO_DEDUCTIBLE.values())]:
        assert norm(q) in norm(chunks[cid]), (cid, q)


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
