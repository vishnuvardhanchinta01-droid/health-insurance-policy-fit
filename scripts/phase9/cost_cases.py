#!/usr/bin/env python3
"""E4 step 1: build the 20 cost cases and their exact gold from the cost engine (no LLM).
  PYTHONPATH=scripts/cost .venv/bin/python scripts/phase9/cost_cases.py
6 premium cases (one number) and 14 out-of-pocket cases (insurer pays, person pays). Every OOP case must have exact=True in the engine:
no value that lives only in the Policy Schedule is needed (Care room limit comes from the CIS rule: 1% of sum insured a day below Rs 5 lakh).
Bills are illustrative inputs chosen by the project. Output: eval/phase9/cost_cases.json
"""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "cost"))
from premium import premium
from oop import out_of_pocket


def bill(room_rent, doctor=0, nursing=0, ot=0, meds=0, other=0):
    items = [("room and boarding", room_rent, "room_rent"), ("doctors' fees", doctor, "doctor_fees"), ("nursing", nursing, "nursing"),
             ("operation theatre", ot, "ot"), ("medicines and consumables", meds, "medicines"), ("investigations and other", other, "other")]
    return [{"name": n, "amount": a, "category": c} for n, a, c in items if a]


PREM = [  # id, policy, ages, city, sum_insured, variant, tests
    ("c01", "tata_medicare_plus", [31], "Hyderabad", 1_000_000, "deductible_2L", "rate lookup, age band 19-35"),
    ("c02", "niva_aspire", [40], "Pune", 500_000, "gold_plus", "rate lookup, zone and age band"),
    ("c03", "niva_reassure", [34], "Hyderabad", 1_000_000, None, "rate lookup, zone2"),
    ("c04", "niva_reassure", [62, 60], "Delhi", 1_000_000, None, "floater priced at the eldest member's age band"),
    ("c05", "niva_aspire", [56], "Delhi", 1_000_000, "gold_plus", "rate lookup, older age band"),
    ("c06", "tata_medicare_plus", [62], "Delhi", 1_000_000, "deductible_2L", "rate lookup, senior age band"),
]
OOP = [  # id, policy, bill, days, policy_age_days, sum_insured, kwargs, tests
    ("c07", "care_classic", bill(4000 * 3, 60000, 8000, 0, 20000, 30000), 3, 400, 1_000_000, dict(entry_age=62, room_type="single private ac"), "co-payment 20% on the whole bill (room within limit)"),
    ("c08", "care_classic", bill(6000 * 3, 50000, 10000, 30000, 25000, 20000), 3, 400, 400_000, dict(entry_age=62), "proportionate deduction (room above 1% of SI a day) then co-payment"),
    ("c09", "care_classic", bill(5000 * 4, 70000, 12000, 20000, 30000, 15000), 4, 400, 300_000, dict(entry_age=45), "proportionate deduction only, no co-payment (entry age under 61)"),
    ("c10", "care_classic", bill(4000 * 2, 40000, 5000, 0, 15000, 10000), 2, 20, 1_000_000, dict(entry_age=45, room_type="shared"), "initial waiting period not over (day 20)"),
    ("c11", "care_classic", bill(4000 * 3, 50000, 8000, 0, 20000, 12000), 3, 400, 1_000_000, dict(entry_age=45, pre_existing_months=20, room_type="shared"), "pre-existing waiting period not over (20 of 36 months)"),
    ("c12", "care_classic", bill(4000 * 3, 90000, 15000, 40000, 60000, 45000), 3, 400, 500_000, dict(entry_age=40, sum_insured_used=400_000, room_type="shared"), "sum insured exhausted (Rs 1 lakh left)"),
    ("c13", "care_classic", bill(3500 * 3, 120000, 15000, 40000, 70000, 55000), 3, 400, 400_000, dict(entry_age=62, sum_insured_used=250_000), "co-payment then sum-insured cap (Rs 1.5 lakh left)"),
    ("c14", "care_classic", bill(3500 * 3, 90000, 10000, 0, 40000, 30000), 3, 400, 1_000_000, dict(entry_age=45, room_type="shared"), "control: no rule triggers, insurer pays the whole bill"),
    ("c15", "care_classic", bill(4500 * 5, 200000, 30000, 90000, 120000, 80000), 5, 400, 1_000_000, dict(entry_age=64, room_type="single private ac"), "co-payment 20% on a large bill"),
    ("c16", "tata_medicare_plus", bill(0, 100000, 0, 0, 50000, 50000), 3, 15, 1_000_000, dict(entry_age=40, variant="deductible_2L"), "initial waiting period not over (day 15)"),
    ("c17", "niva_reassure", bill(0, 80000, 0, 0, 40000, 30000), 3, 10, 1_000_000, dict(entry_age=35), "initial waiting period not over (day 10)"),
    ("c18", "niva_reassure", bill(0, 80000, 0, 0, 40000, 30000), 3, 400, 1_000_000, dict(entry_age=35, pre_existing_months=12), "pre-existing waiting period not over (12 of 36 months)"),
    ("c19", "care_classic", bill(9000 * 2, 80000, 20000, 60000, 40000, 30000), 2, 400, 300_000, dict(entry_age=62), "large proportionate deduction, co-payment, all in one"),
    ("c20", "care_classic", bill(2500 * 3, 40000, 6000, 0, 18000, 9000), 3, 400, 250_000, dict(entry_age=61), "co-payment from the age-61 boundary, room within 1% of SI"),
]


def main():
    cases = []
    for cid, pol, ages, city, si, var, tests in PREM:
        r = premium(pol, ages, si, city=city, variant=var)
        assert r["status"] == "ok", (cid, r.get("reason"))
        cases.append(dict(id=cid, kind="premium", policy=pol, tests=tests, ages=ages, city=city, sum_insured=si, variant=var, gold=dict(premium=r["premium"])))
    for cid, pol, items, days, pad, si, kw, tests in OOP:
        r = out_of_pocket(pol, items, days, pad, si, **kw)
        assert r["status"] in ("ok", "excluded") and r["exact"], (cid, r["status"], r["unresolved"])
        cases.append(dict(id=cid, kind="oop", policy=pol, tests=tests, bill_items=items, days_in_hospital=days, policy_age_days=pad, sum_insured=si, kwargs=kw,
                          gold=dict(insurer_pays=r["insurer_pays"], person_pays=r["person_pays"], total_bill=r["total_bill"])))
    json.dump(cases, open(ROOT / "eval/phase9/cost_cases.json", "w"), indent=1)
    for c in cases:
        print(c["id"], c["policy"], c["gold"])


if __name__ == "__main__":
    main()
