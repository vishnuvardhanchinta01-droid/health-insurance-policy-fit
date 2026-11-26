#!/usr/bin/env python3
"""Out-of-pocket tests: expected values computed by hand (arithmetic in the comments).
Run:  .venv/bin/python tests/cost/test_oop.py

Standard bill B (3 days): room 30,000 (Rs 10,000/day) + surgeon 50,000 + medicines 20,000 = 100,000.
Associated medical expenses (room, nursing, OT, doctors' fees) = 80,000."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "cost"))
from oop import out_of_pocket

B = [{"name": "room", "amount": 30000, "category": "room_rent"},
     {"name": "surgeon", "amount": 50000, "category": "doctor_fees"},
     {"name": "medicines", "amount": 20000, "category": "medicines"}]
NO_ROOM = [{"name": "surgery package", "amount": 100000, "category": "other"}]
L10 = 1_000_000
CASES = []


def case(name, policy, expect, **kw):
    CASES.append((name, policy, expect, kw))


def base(**over):
    kw = dict(bill_items=B, days_in_hospital=3, policy_age_days=400, sum_insured=L10)
    kw.update(over)
    return kw


# ---------------- Care ----------------
# entry 62, eligible Rs 5,000/day: 10,000 > 5,000 -> AME 80,000 x 5,000/10,000 = 40,000; bill 100,000 - 40,000 = 60,000; 20% co-pay -> 48,000
case("care: room rent above cap + age-61 co-pay", "care_classic", dict(insurer=48000, person=52000, exact=True),
     **base(entry_age=62, schedule={"eligible_room_rent_per_day": 5000}))
# entry 40, room within the cap (10,000 <= 15,000): nothing reduced
case("care: room within cap, no co-pay", "care_classic", dict(insurer=100000, person=0, exact=True),
     **base(entry_age=40, schedule={"eligible_room_rent_per_day": 15000}))
# entry 40, cap 5,000: 100,000 - 40,000 = 60,000, no co-pay
case("care: room rent above cap, no co-pay", "care_classic", dict(insurer=60000, person=40000, exact=True),
     **base(entry_age=40, schedule={"eligible_room_rent_per_day": 5000}))
# hospital without differential billing: AME not pro-rated (Care 2.2.26 note)
case("care: no differential billing -> no pro-rating", "care_classic", dict(insurer=100000, person=0, exact=True),
     **base(entry_age=40, differential_billing=False, schedule={"eligible_room_rent_per_day": 5000}))
# policy is 20 days old, illness: 30-day initial wait -> insurer pays nothing
case("care: initial waiting period not over", "care_classic", dict(insurer=0, person=100000, status="excluded"),
     **base(policy_age_days=20, entry_age=40))
# same day count but accident: initial wait does not apply
case("care: accident skips initial wait", "care_classic", dict(insurer=100000, person=0, exact=True),
     **base(policy_age_days=20, entry_age=40, claim_type="accident", schedule={"eligible_room_rent_per_day": 15000}))
# pre-existing, 12 months of cover < 36
case("care: pre-existing wait not over (12 < 36)", "care_classic", dict(insurer=0, person=100000, status="excluded"),
     **base(entry_age=40, pre_existing_months=12))
# pre-existing, 40 months >= 36
case("care: pre-existing wait over (40 >= 36)", "care_classic", dict(insurer=100000, person=0, exact=True),
     **base(entry_age=40, pre_existing_months=40, schedule={"eligible_room_rent_per_day": 15000}))
# optional cover cuts PED wait to 24: 30 months passes
case("care: pre-existing wait with the 24-month cover", "care_classic", dict(insurer=100000, person=0, exact=True),
     **base(entry_age=40, pre_existing_months=30, ped_cover_reduced=True, schedule={"eligible_room_rent_per_day": 15000}))
# sum insured 100,000, 70,000 used: only 30,000 left; payable 100,000 -> 30,000
case("care: sum insured nearly exhausted", "care_classic", dict(insurer=30000, person=70000, exact=True),
     **base(entry_age=40, sum_insured=100000, sum_insured_used=70000, schedule={"eligible_room_rent_per_day": 15000}))
# room limit not given: rule unresolved, insurer pays at most 100,000
case("care: room limit missing -> unresolved", "care_classic", dict(insurer=100000, person=0, exact=False, unresolved_has="room-rent limit"),
     **base(entry_age=40))
# entry age missing: age co-pay unresolved
case("care: entry age missing -> co-pay unresolved", "care_classic", dict(insurer=100000, person=0, exact=False, unresolved_has="co-payment"),
     **base(schedule={"eligible_room_rent_per_day": 15000}))
# small bill: 1,000 with 20% co-pay -> 800
case("care: small bill, co-pay 20%", "care_classic", dict(insurer=800, person=200, exact=True),
     **base(bill_items=[{"name": "consult", "amount": 1000, "category": "other"}], days_in_hospital=0, entry_age=70))
# deductible 50,000 from the schedule: bill 100,000 (no room) -> 50,000
case("care: optional deductible 50,000", "care_classic", dict(insurer=50000, person=50000, exact=True),
     **base(bill_items=NO_ROOM, entry_age=40, schedule={"deductible": 50000}))
# bill 30,000 below deductible 50,000 -> insurer pays 0
case("care: bill below deductible", "care_classic", dict(insurer=0, person=30000, exact=True),
     **base(bill_items=[{"name": "x", "amount": 30000, "category": "other"}], days_in_hospital=0, entry_age=40, schedule={"deductible": 50000}))
# deductible already used up this year: nothing more deducted
case("care: deductible already met", "care_classic", dict(insurer=100000, person=0, exact=True),
     **base(bill_items=NO_ROOM, entry_age=40, schedule={"deductible": 50000}, deductible_used=50000))
# maternity not opted
case("care: maternity not opted", "care_classic", dict(insurer=0, person=100000, status="excluded"),
     **base(claim_type="maternity", entry_age=30))
# maternity opted, 16 months in, 24-month wait not over
case("care: maternity wait not over", "care_classic", dict(insurer=0, person=100000, status="excluded"),
     **base(claim_type="maternity", entry_age=30, maternity_opted=True, policy_age_days=500))
# maternity opted, 26 months in, limit only in schedule -> unresolved limit
case("care: maternity limit in schedule only", "care_classic", dict(insurer=100000, person=0, exact=False, unresolved_has="maternity limit"),
     **base(claim_type="maternity", entry_age=30, maternity_opted=True, policy_age_days=800, bill_items=NO_ROOM, days_in_hospital=2))
# sub-limit amount only in the schedule (cataract): unresolved
case("care: cataract sub-limit in schedule only", "care_classic", dict(insurer=100000, person=0, exact=False, unresolved_has="cataract"),
     **base(bill_items=[{"name": "cataract", "amount": 100000, "category": "other", "sublimit": "cataract"}], days_in_hospital=0, entry_age=40))
# ---------------- Tata ----------------
# deductible 2 lakh, bill 500,000 (no room): 300,000 pays; room/co-pay not stated -> inexact, 300,000 is the maximum
case("tata: deductible 2 lakh on a 5 lakh bill", "tata_medicare_plus", dict(insurer=300000, person=200000, exact=False),
     **base(bill_items=[{"name": "package", "amount": 500000, "category": "other"}], days_in_hospital=0, variant="deductible_2L"))
# bill 100,000 below the 2 lakh deductible
case("tata: bill below deductible", "tata_medicare_plus", dict(insurer=0, person=100000),
     **base(variant="deductible_2L"))
# sum insured 300,000, bill 800,000: 800,000 - 200,000 = 600,000 -> capped at 300,000
case("tata: sum insured cap after deductible", "tata_medicare_plus", dict(insurer=300000, person=500000),
     **base(bill_items=[{"name": "package", "amount": 800000, "category": "other"}], days_in_hospital=0, variant="deductible_2L", sum_insured=300000))
case("tata: maternity excluded (Excl18)", "tata_medicare_plus", dict(insurer=0, person=100000, status="excluded"),
     **base(claim_type="maternity", variant="deductible_2L"))
case("tata: no variant -> deductible unresolved", "tata_medicare_plus", dict(exact=False, unresolved_has="Tata deductible"),
     **base(bill_items=NO_ROOM, days_in_hospital=0))
case("tata: pre-existing wait not over (20 < 36)", "tata_medicare_plus", dict(insurer=0, person=100000, status="excluded"),
     **base(variant="deductible_2L", pre_existing_months=20))
# ---------------- Reassure ----------------
# ambulance 5,000 capped at 2,000 -> 100,000 - 3,000 = 97,000 (room not on bill; the CIS says co-payment NA and deductible NA -> exact; changed in cleanup D2, was inexact)
case("reassure: ambulance sub-limit Rs 2,000", "niva_reassure", dict(insurer=97000, person=3000, exact=True),
     **base(bill_items=[{"name": "ambulance", "amount": 5000, "category": "other", "sublimit": "emergency_ambulance"},
                        {"name": "treatment", "amount": 95000, "category": "other"}], days_in_hospital=0))
case("reassure: pre-existing wait not over (20 < 36)", "niva_reassure", dict(insurer=0, person=100000, status="excluded"),
     **base(pre_existing_months=20))
case("reassure: maternity excluded (Excl18)", "niva_reassure", dict(insurer=0, person=100000, status="excluded"),
     **base(claim_type="maternity"))
case("reassure: room pro-rating formula not stated -> unresolved", "niva_reassure", dict(exact=False, unresolved_has="room-rent limit"),
     **base(schedule={"eligible_room_rent_per_day": 5000}))
case("reassure: initial wait (10 days)", "niva_reassure", dict(insurer=0, person=100000, status="excluded"),
     **base(policy_age_days=10))
# ---------------- Aspire ----------------
# room 10,000 > 5,000: AME 80,000 x 0.5 = 40,000 cut -> 60,000; co-pay not stated -> inexact
case("aspire: room pro-rating (formula in 6.2.4)", "niva_aspire", dict(insurer=60000, person=40000, exact=False),
     **base(schedule={"eligible_room_rent_per_day": 5000}))
case("aspire: pre-existing wait depends on variant -> unresolved", "niva_aspire", dict(insurer=None, status="unresolved_eligibility", if_covered=100000),
     **base(bill_items=NO_ROOM, days_in_hospital=0, pre_existing_months=20))
case("aspire: maternity wait/limit depend on variant", "niva_aspire", dict(insurer=None, status="unresolved_eligibility"),
     **base(claim_type="maternity", bill_items=NO_ROOM, days_in_hospital=0))
case("aspire: initial wait (10 days)", "niva_aspire", dict(insurer=0, person=100000, status="excluded"),
     **base(policy_age_days=10))


def check(r, e):
    bad = []
    if "insurer" in e and r["insurer_pays"] != e["insurer"]:
        bad.append(f"insurer {r['insurer_pays']} != {e['insurer']}")
    if "person" in e and r["person_pays"] != e["person"]:
        bad.append(f"person {r['person_pays']} != {e['person']}")
    if "exact" in e and r["exact"] != e["exact"]:
        bad.append(f"exact {r['exact']} != {e['exact']}")
    if "status" in e and r["status"] != e["status"]:
        bad.append(f"status {r['status']} != {e['status']}")
    if "if_covered" in e and r.get("insurer_pays_if_covered") != e["if_covered"]:
        bad.append(f"if_covered {r.get('insurer_pays_if_covered')} != {e['if_covered']}")
    if "unresolved_has" in e and not any(e["unresolved_has"] in u for u in r["unresolved"]):
        bad.append(f"unresolved list lacks {e['unresolved_has']!r}: {r['unresolved']}")
    return bad


def run():
    fails = 0
    for name, policy, e, kw in CASES:
        r = out_of_pocket(policy, **kw)
        bad = check(r, e)
        # every applied or excluded step must carry a clause citation, except those fed from the caller's schedule
        for s in r["steps"]:
            if s["status"] in ("applied", "excluded") and not s["clause"]:
                bad.append(f"step {s['rule']} has no clause")
        print(("PASS " if not bad else "FAIL ") + name, "; ".join(bad))
        fails += bool(bad)
    print(f"\n{len(CASES) - fails}/{len(CASES)} out-of-pocket cases passed")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
