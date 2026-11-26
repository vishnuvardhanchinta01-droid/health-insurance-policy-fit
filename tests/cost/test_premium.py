#!/usr/bin/env python3
"""Premium tests: every expected value is computed by hand from cells of data/parsed/rates/<policy>.csv
(the cell values are written in the comments). Run:  .venv/bin/python tests/cost/test_premium.py"""
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "cost"))
from premium import premium

D = date(2026, 11, 19)   # after 22 Sept 2025: GST on individual/floater premiums is exempt
L10 = 1_000_000
CASES = []   # (name, kwargs, expected premium or None for not_stated)


def case(name, policy, expected, **kw):
    CASES.append((name, policy, kw, expected))


# ---- Tata (per person, deductible variants; cells: 2L variant, 10 lakh: 19-35 4914, 36-45 5811, 56-60 12679, 61-65 22035)
case("tata single 30y", "tata_medicare_plus", 4914, ages=[30], sum_insured=L10, variant="deductible_2L")
case("tata floater 30+40", "tata_medicare_plus", 8580, ages=[30, 40], sum_insured=L10, variant="deductible_2L")        # (4914+5811)=10725 x 0.80 = 8580
case("tata individual policies 30+40", "tata_medicare_plus", 10725, ages=[30, 40], sum_insured=L10, variant="deductible_2L", floater=False)  # no floater discount
case("tata floater 62+60", "tata_medicare_plus", 27771, ages=[62, 60], sum_insured=L10, variant="deductible_2L")        # (22035+12679)=34714 x 0.8 = 27771.2 -> 27771
case("tata floater 62+60 global", "tata_medicare_plus", 30548, ages=[62, 60], sum_insured=L10, variant="deductible_2L", global_cover=True)  # 34714 x 1.1 x 0.8 = 30548.32
case("tata 3-year single", "tata_medicare_plus", 13268, ages=[30], sum_insured=L10, variant="deductible_2L", term_years=3)  # ages 30,31,32 all 19-35: 3 x 4914 = 14742 x 0.9 = 13267.8
case("tata 5L deductible 71+ 3L", "tata_medicare_plus", 2950, ages=[75], sum_insured=300000, variant="deductible_5L")    # cell: 2,950
case("tata rate-chart illustration A", "tata_medicare_plus", 5181, ages=[35, 30], sum_insured=500000, variant="deductible_2L")   # printed in the chart: 5,181
case("tata rate-chart illustration B", "tata_medicare_plus", 5699, ages=[35, 30], sum_insured=500000, variant="deductible_2L", global_cover=True)  # printed: 5,699
case("tata rate-chart illustration C", "tata_medicare_plus", 11140, ages=[35, 30, 7], sum_insured=L10, variant="deductible_5L", global_cover=True, term_years=3)  # printed: 11,140
case("tata no variant -> not stated", "tata_medicare_plus", None, ages=[30], sum_insured=L10)
case("tata sum insured not in chart -> not stated", "tata_medicare_plus", None, ages=[30], sum_insured=700000, variant="deductible_2L")
# ---- Care (Zone 3 base, loadings 35% / 20%; cells 2A: 18-35 10L 11269, 61-65 10L 39264)
case("care 2A Hyderabad (zone 3)", "care_classic", 11269, ages=[31, 29], sum_insured=L10, city="Hyderabad", assume_eldest_for_care=True)
case("care 2A Delhi (zone 1, +35%)", "care_classic", 53006, ages=[62, 60], sum_insured=L10, city="Delhi", assume_eldest_for_care=True)  # 39264 x 1.35 = 53006.4
case("care 2A Bangalore (zone 2, +20%)", "care_classic", 13523, ages=[31, 29], sum_insured=L10, city="Bangalore", assume_eldest_for_care=True)  # 11269 x 1.2 = 13522.8
case("care 2-year", "care_classic", 21693, ages=[31, 29], sum_insured=L10, city="Hyderabad", assume_eldest_for_care=True, term_years=2)  # 11269 + 11269 x 0.925 = 21693.3
case("care 3-year", "care_classic", 31835, ages=[31, 29], sum_insured=L10, city="Hyderabad", assume_eldest_for_care=True, term_years=3)  # + 11269 x 0.9 -> 31835.4
case("care 2A1C eldest 40, 5L", "care_classic", 12117, ages=[40, 38, 5], sum_insured=500000, city="Hyderabad", assume_eldest_for_care=True)  # cell 2A1C 36-45 5L = 12117
case("care floater age basis not stated -> not stated", "care_classic", None, ages=[31, 29], sum_insured=L10, city="Hyderabad")
case("care individual has no grid -> not stated", "care_classic", None, ages=[31], sum_insured=L10, city="Hyderabad")
# ---- Reassure (eldest member; cells 2A: zone2 18-35 10L 18486, zone1 61-65 10L 71802, zone3 5L 56-59 38790, band 60 34135; 1A zone3 36-40 5L 11833)
case("reassure 2A Hyderabad (zone 2)", "niva_reassure", 18486, ages=[31, 29], sum_insured=L10, city="Hyderabad")
case("reassure 2A Delhi (zone 1)", "niva_reassure", 71802, ages=[62, 60], sum_insured=L10, city="Delhi")
case("reassure single, rest of India (zone 3)", "niva_reassure", 11833, ages=[38], sum_insured=500000, city="Chennai")
case("reassure eldest 59 uses band 56-59", "niva_reassure", 38790, ages=[59, 50], sum_insured=500000, city="Chennai")
case("reassure eldest 60 uses band 60 (priced below 56-59)", "niva_reassure", 34135, ages=[60, 57], sum_insured=500000, city="Chennai")
case("reassure 2-year -> not stated", "niva_reassure", None, ages=[31, 29], sum_insured=L10, city="Hyderabad", term_years=2)
# ---- Aspire (4 variants; cells: gold 2A z3 31-35 10L 10995; titanium 2A z1 61-65 10L 53937; diamond 1A z4 18-25 5L 6905; platinum 2A1C z2 36-40 7.5L 20578; gold 1A z1 75+ 3L 66889)
case("aspire gold 2A Hyderabad (zone 3)", "niva_aspire", 10995, ages=[31, 29], sum_insured=L10, city="Hyderabad", variant="gold_plus")
case("aspire titanium 2A Delhi (zone 1)", "niva_aspire", 53937, ages=[62, 60], sum_insured=L10, city="Delhi", variant="titanium_plus")
case("aspire diamond single Bengaluru (zone 4)", "niva_aspire", 6905, ages=[20], sum_insured=500000, city="Bengaluru", variant="diamond_plus")
case("aspire platinum 2A1C Mumbai (zone 2)", "niva_aspire", 20578, ages=[38, 36, 5], sum_insured=750000, city="Mumbai", variant="platinum_plus")
case("aspire gold single 78y Delhi", "niva_aspire", 66889, ages=[78], sum_insured=300000, city="Delhi", variant="gold_plus")
case("aspire no variant -> not stated", "niva_aspire", None, ages=[31, 29], sum_insured=L10, city="Hyderabad")


def run():
    fails = 0
    for name, policy, kw, expected in CASES:
        r = premium(policy, on_date=D, **kw)
        got = r["premium"] if r["status"] == "ok" else None
        ok = got == expected and (expected is not None or r["status"] == "not_stated")
        if ok and expected is not None:
            ok = r["gst"] == 0 and bool(r["citations"])    # GST exempt on this date; every premium carries a cell citation
        print(("PASS " if ok else "FAIL ") + name, "" if ok else f"expected {expected}, got {got} ({r.get('reason')})")
        fails += not ok
    print(f"\n{len(CASES) - fails}/{len(CASES)} premium cases passed")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
