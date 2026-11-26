#!/usr/bin/env python3
"""Multi-year cost and break-even tests. Expected values are computed by hand from cells of data/parsed/rates/<policy>.csv (cells in the comments).
Run:  .venv/bin/python tests/cost/test_multiyear.py"""
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "cost"))
import multiyear as M
from oop import out_of_pocket
from premium import premium

D = date(2026, 11, 19)
L10 = 1_000_000
RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append(ok)
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  {detail}"))


def my(policy, ages, years, **a):
    return M.multi_year_cost(policy, ages, years, dict(sum_insured=L10, on_date=D, **a))


# 1. one year equals the plain premium
r = my("care_classic", [31, 29], 1, city="Hyderabad")
check("1 year equals premium()", r["total"] == premium("care_classic", [31, 29], L10, city="Hyderabad", on_date=D, assume_eldest_for_care=True)["premium"] == 11269, r["total"])
# 2. Care 2A Hyderabad, eldest 59, 60, 61: cells 56-60 30474, 56-60 30474, 61-65 39264 -> 100212 (band changes in year 3)
r = my("care_classic", [59, 50], 3, city="Hyderabad")
check("Care band change in year 3", r["total"] == 100212 and [y["premium"] for y in r["per_year"]] == [30474, 30474, 39264], r["total"])
# 3. Tata floater (20% off) [34,44]: y1 and y2 (4914+5811) x 0.8 = 8580; y3 ages 36,46: (5811+9135) x 0.8 = 11956.8 -> 11957; total 29117
r = my("tata_medicare_plus", [34, 44], 3, variant="deductible_2L")
check("Tata floater ages rise", r["total"] == 29117 and [y["premium"] for y in r["per_year"]] == [8580, 8580, 11957], r["total"])
# 4. ReAssure 2A Delhi (zone 1), eldest 59, 60, 61: 60711 + 53426 (the chart's own non-monotone '60' row) + 71802 = 185939
r = my("niva_reassure", [59, 56], 3, city="Delhi")
check("ReAssure follows the printed chart incl. the '60' row", r["total"] == 185939, r["total"])
# 5. assumptions are labelled in every output
check("assumptions labelled", any("one year older" in x for x in r["assumptions"]) and any("chart unchanged" in x for x in r["assumptions"]))
# 6. prepaid Care 3-year uses the chart's tenure discount (same figure as the premium test: 31835)
r = my("care_classic", [31, 29], 3, city="Hyderabad", prepaid_term=True)
check("Care prepaid 3-year tenure discount", r["status"] == "ok" and r["total"] == 31835, r)
# 7. ReAssure states no tenure discount -> not stated, nothing guessed
r = my("niva_reassure", [31, 29], 3, city="Delhi", prepaid_term=True)
check("ReAssure prepaid -> not stated", r["status"] == "not_stated" and r["total"] is None)
# 8. missing sum insured and missing Tata variant -> not stated
check("no sum insured -> not stated", M.multi_year_cost("care_classic", [30, 28], 2, {"city": "Delhi"})["status"] == "not_stated")
check("Tata without variant -> not stated", my("tata_medicare_plus", [30], 2)["status"] == "not_stated")
# 9. years must be a whole number >= 1
try:
    my("care_classic", [31, 29], 0, city="Delhi"); check("years=0 raises", False)
except ValueError:
    check("years=0 raises", True)

# ---- break-even, persona P4 (62 and 60, Delhi, 10 lakh): Care 2A zone 1 = 39264 x 1.35 = 53006 a year; ReAssure 2A zone 1 = 71802 a year (eldest 62, 63, 64 all in 61-65)
P4 = dict(ages=[62, 60], sum_insured=L10, city="Delhi", entry_age=62, on_date=D)
CARE, RE = dict(policy="care_classic"), dict(policy="niva_reassure")
be = M.break_even(CARE, RE, [], P4, 3)
check("totals without bills = premiums (3 x 53006, 3 x 71802)", be["a"]["total"] == 159018 and be["b"]["total"] == 215406, (be["a"]["total"], be["b"]["total"]))
# 10. Care has the 20% age co-pay (entry age 62), ReAssure none: equal at (215406 - 159018) / 0.2 = 281940
sb = be["single_bill_break_even"]["bill"]
check("single-bill break-even = premium gap / co-pay = 281,940", sb is not None and abs(sb - 281940) <= 1, sb)
# 11. the same answer is the point where the two totals really are equal when recomputed with the engine
bill = [{"name": "bill", "amount": sb, "category": "other"}]
ca = 159018 + out_of_pocket("care_classic", bill, 1, 400, L10, entry_age=62)["person_pays"]
cr = 215406 + out_of_pocket("niva_reassure", bill, 1, 400, L10, entry_age=62)["person_pays"]
check("totals equal at the break-even bill", abs(ca - cr) <= 1, (ca, cr))
# 12. one scenario: total = premiums + the person's share from out_of_pocket()
sc = dict(name="illness", bill_items=[{"name": "room", "amount": 30000, "category": "room_rent"}, {"name": "rest", "amount": 70000, "category": "other"}], days_in_hospital=3, policy_age_days=400, claim_type="illness")
be = M.break_even(CARE, RE, [sc], P4, 3)
oa = M._oop(CARE, P4, sc)["person_pays"]
check("scenario person-pays added to premiums", be["a"]["total"] == 159018 + oa and be["a"]["out_of_pocket"] == oa, (be["a"]["total"], oa))
# 13. a claim inside the 30-day initial wait is not paid, so the person pays the whole bill in both policies and the gap is the premium gap
sc0 = dict(sc, name="too early", policy_age_days=10)
be = M.break_even(CARE, RE, [sc0], P4, 3)
check("claim before the initial wait: person pays all, gap = premium gap", be["a"]["out_of_pocket"] == 100000 == be["b"]["out_of_pocket"] and be["difference"] == 56388 and be["cheaper"] == "care_classic", be)
# 14. A not cheaper than B -> no break-even bill, with the reason
sb2 = M.break_even(RE, CARE, [], P4, 3)["single_bill_break_even"]
check("pricier A first -> no break-even, reason given", sb2["bill"] is None and "not cheaper" in sb2["reason"], sb2)
# 15. a policy that cannot be priced (Aspire without variant) -> not stated, no total
be = M.break_even(CARE, dict(policy="niva_aspire"), [], P4, 3)
check("unpriced policy -> not stated, no cheaper", be["b"]["status"] == "not_stated" and "cheaper" not in be and be["single_bill_break_even"]["bill"] is None)

print(f"{sum(RESULTS)}/{len(RESULTS)} passed")
sys.exit(0 if all(RESULTS) else 1)
