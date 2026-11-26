"""Premium lookup: deterministic, no LLM. Reads data/parsed/rates/<policy>.csv.

    from premium import premium
    r = premium("niva_reassure", ages=[31, 29], city="Hyderabad", sum_insured=1_000_000)
    r["status"]    -> "ok" or "not_stated"
    r["premium"]   -> rupees, tax-exclusive, 1-year base plan unless term_years says otherwise
    r["steps"]     -> every step of the arithmetic, so the number can be checked by hand
    r["citations"] -> rate-chart page and cell for each looked-up value
    r["assumptions"], r["notes"] -> what was assumed, what the document does not say

If the document does not state something the lookup needs (for example, Care does not say which
member's age prices a floater), the result is "not_stated" with a reason. Nothing is guessed.
"""
import csv
import re
from datetime import date
from functools import lru_cache
from pathlib import Path

import rules_config as rc
import validate as V

ROOT = Path(__file__).resolve().parent.parent.parent
POLICIES = ("tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire")


def _ns(policy, reason, **extra):
    r = {"status": "not_stated", "policy_id": policy, "premium": None, "reason": reason,
         "steps": [], "citations": [], "assumptions": [], "notes": []}
    r.update(extra)
    return r


@lru_cache(maxsize=None)
def _rates(policy):
    """{(variant, zone, family_type, age_band, sum_insured): (premium, page)}"""
    table = {}
    with open(ROOT / "data/parsed/rates" / f"{policy}.csv", newline="") as f:
        for row in csv.DictReader(f):
            key = (row["plan_or_variant"], row["zone"], row["family_type"], row["age_band"], int(row["sum_insured"]))
            table[key] = (int(row["premium"]), int(row["source_page"]))
    return table


def band_range(label):
    """'19-35yrs' -> (19, 35); '71+yrs' -> (71, 200); '91days-18yrs' -> (0, 18); '60' -> (60, 60)."""
    s = label.replace("yrs", "")
    if s.startswith("91days"):
        return 0, int(s.split("-")[1])
    if s.endswith("+"):
        return int(s[:-1]), 200
    if "-" in s:
        lo, hi = s.split("-")
        return int(lo), int(hi)
    return int(s), int(s)


def band_for_age(policy, age):
    labels = {k[3] for k in _rates(policy)}
    for lab in labels:
        lo, hi = band_range(lab)
        if lo <= age <= hi:
            return lab
    return None


def zone_for_city(policy, city):
    """Returns (zone, how). how says whether the city was named in the document or fell under 'rest of India'."""
    z = rc.ZONES[policy]
    if z.get("all_zones"):
        return "all", "the chart has one rate for all of India"
    c = city.strip().lower()
    for zone, cities in z["cities"].items():
        if c in cities:
            return zone, f"{city} is named in {zone} ({z['doc']} p{z['page']})"
    return z["default"], f"{city} is not named in any zone list, so 'rest of India' ({z['default']}) applies"


def family_type(ages):
    adults = sum(1 for a in ages if a >= 18)
    kids = len(ages) - adults
    return f"{adults}A" + (f"{kids}C" if kids else "")


def gst_for(group_policy, on_date):
    g = rc.GST
    if group_policy:
        return g["group_rate"], "group policy: 18%"
    if on_date >= g["individual_exempt_from"]:
        return g["individual_rate_after"], f"individual/floater policy on or after {g['individual_exempt_from']}: exempt (project config)"
    return g["individual_rate_before"], "individual/floater policy before 22 Sept 2025: 18%"


def _lookup(policy, variant, zone, fam, band, si, cites, steps, label=""):
    hit = _rates(policy).get((variant, zone, fam, band, si))
    if hit is None:
        return None
    prem, page = hit
    cell = f"variant={variant} zone={zone} family={fam} age_band={band} sum_insured={si}"
    cites.append({"doc": "rate_chart", "file": f"data/raw/{policy}/rate_chart.pdf", "page": page, "cell": cell, "value": prem})
    steps.append(f"{label}rate chart p{page}: {cell} -> Rs {prem:,}")
    return prem


def _finish(res, pre_tax, group_policy, on_date):
    rate, why = gst_for(group_policy, on_date)
    res["premium"] = pre_tax
    res["gst_rate"] = rate
    res["gst"] = round(pre_tax * rate)
    res["total_with_gst"] = pre_tax + res["gst"]
    res["steps"].append(f"GST: {why}; GST Rs {res['gst']:,}")
    res["tax_basis"] = "premium is tax-exclusive (rate chart); GST shown separately"
    return res


def premium(policy, ages, sum_insured, city=None, zone=None, term_years=1, variant=None, floater=None,
            global_cover=False, assume_eldest_for_care=False, group_policy=False, on_date=None):
    V.policy(policy)
    for i, a in enumerate(ages or []):
        V.age(f"ages[{i}]", a)
    V.amount("sum_insured", sum_insured)
    if isinstance(term_years, bool) or not isinstance(term_years, int) or term_years < 1:
        raise V.InputError(f"term_years must be a whole number of at least 1, got {term_years!r}")
    if zone is not None:
        V.zone(policy, zone)
    on_date = on_date or date.today()
    res = {"status": "ok", "policy_id": policy, "premium": None, "steps": [], "citations": [], "assumptions": [],
           "notes": ["Base plan only, rate-chart premium. Riders and optional benefits are not priced."],
           "inputs": {"ages": list(ages), "sum_insured": sum_insured, "city": city, "zone": zone, "term_years": term_years, "variant": variant}}
    if not ages:
        return _ns(policy, "no ages given")
    floater = (len(ages) > 1) if floater is None else floater
    steps, cites = res["steps"], res["citations"]

    # ---------------- Tata: per-person rates, discounts from the rate chart ----------------
    if policy == "tata_medicare_plus":
        if variant is None:
            return _ns(policy, "Tata prices six deductible variants (2/3/5/10/15/20 lakh); pass variant='deductible_2L' etc.")
        if term_years not in rc.TATA["term_discount"]:
            return _ns(policy, f"rate chart gives term discounts for 1, 2 and 3 years only, not {term_years}")
        total_ind = 0
        for k in range(term_years):
            for i, a in enumerate(ages):
                age_k = a + k
                band = band_for_age(policy, age_k)
                p = _lookup(policy, variant, "all", "1A", band, sum_insured, cites, steps, f"member {i + 1}, year {k + 1} (age {age_k}): ")
                if p is None:
                    return _ns(policy, f"sum insured Rs {sum_insured:,} is not in the Tata rate chart for {variant} (age band {band})")
                total_ind += p
        steps.append(f"total individual premium over {term_years} year(s) = Rs {total_ind:,}")
        n = len(ages)
        fd = 0.0
        if floater and n > 1:
            fd = rc.TATA["floater_discount"][n if n in (2, 3) else "more"]
        td = rc.TATA["term_discount"][term_years]
        gl = rc.TATA["global_cover_loading"] if global_cover else 0.0
        val = total_ind * (1 + gl) * (1 - td) * (1 - fd)
        steps.append(f"x (1 + global {gl:.0%}) x (1 - term discount {td:.0%}) x (1 - floater discount {fd:.0%}) = {val:.2f}")
        steps.append("rounded to the nearest rupee (rate chart p3 example: 5180.8 -> 5,181)")
        res["assumptions"].append("Floater = sum of per-person premiums then floater discount, as in the rate chart's illustrations A to C" if floater else "bought as individual policies: per-person premiums added, no floater discount")
        res["notes"].append("Tata is priced by deductible variant: the insurer pays only above the deductible. Premium is not comparable one-to-one with the other policies.")
        res["discount_citation"] = {"doc": "rate_chart", "page": rc.TATA["page"], "what": "term, floater and global-cover discounts/loadings"}
        return _finish(res, int(val + 0.5), group_policy, on_date)

    # ---------------- zone (Care, Reassure, Aspire) ----------------
    if zone is None:
        if city is None:
            return _ns(policy, "city or zone needed")
        zone, how = zone_for_city(policy, city)
        res["assumptions"].append(how)
    res["inputs"]["zone"] = zone

    fam = family_type(ages)
    # ---------------- age used for the band ----------------
    if len(ages) == 1:
        age_for_band = ages[0]
    else:
        info = rc.FLOATER_AGE[policy]
        if info["basis"] == "eldest":
            age_for_band = max(ages)
            steps.append(f"floater age basis: eldest member = {age_for_band} ({info['chunk_id']} p{info['page']}: \"{info['quote'][:90]}...\")")
        elif assume_eldest_for_care:
            age_for_band = max(ages)
            res["assumptions"].append("ASSUMPTION: eldest member's age used for the floater. The Care wording and rate chart do not state the floater age basis.")
        else:
            return _ns(policy, "the document does not state which member's age prices a floater (pass assume_eldest_for_care=True to see an assumed figure)")
    band = band_for_age(policy, age_for_band)
    if band is None:
        return _ns(policy, f"age {age_for_band} is outside the rate chart age bands")

    # ---------------- Care ----------------
    if policy == "care_classic":
        if fam == "1A":
            return _ns(policy, "the Care rate chart has no individual (1A) grid, only family-floater types")
        base_zone = "zone3"
        base = _lookup(policy, "base", base_zone, fam, band, sum_insured, cites, steps, "Zone 3 base: ")
        if base is None:
            return _ns(policy, f"family type {fam} / sum insured Rs {sum_insured:,} is not in the Care rate chart")
        load = rc.ZONES[policy]["loading"][zone]
        annual = base * (1 + load)
        steps.append(f"{zone} loading {load:.0%} on the Zone 3 base (rate chart p1): {base:,} x {1 + load:.2f} = {annual:.2f}")
        annual_r = int(annual + 0.5)
        res["assumptions"].append("annual premium rounded to the nearest rupee (the chart does not state a rounding rule)")
        if term_years == 1:
            val = annual_r
        elif term_years in (2, 3):
            t = rc.CARE_TENURE
            val = annual_r + annual_r * (1 - t["d1"]) + (annual_r * (1 - t["d2"]) if term_years == 3 else 0)
            steps.append(f"multi-year formula ({t['formula']}; d1={t['d1']:.1%}, d2={t['d2']:.0%}) with year-wise rate held at Rs {annual_r:,}: total = {val:.2f}")
            res["assumptions"].append("the same annual rate is used for every year (the formula in the chart is written on the annual rate)")
            val = int(val + 0.5)
        else:
            return _ns(policy, "Care rate chart gives 1, 2 and 3 year terms only")
        return _finish(res, val, group_policy, on_date)

    # ---------------- Reassure / Aspire ----------------
    if term_years != 1:
        return _ns(policy, "the rate chart shows 1-year premiums only; multi-year premium is not stated")
    if policy == "niva_aspire" and variant is None:
        return _ns(policy, "Aspire prices four variants (gold_plus, diamond_plus, platinum_plus, titanium_plus); pass variant=")
    v = variant if policy == "niva_aspire" else "base"
    val = _lookup(policy, v, zone, fam, band, sum_insured, cites, steps)
    if val is None:
        return _ns(policy, f"{fam} / age band {band} / sum insured Rs {sum_insured:,} is not priced in the {policy} rate chart")
    if policy == "niva_aspire":
        res["notes"].append("Chart premiums are inclusive of an unquantified 'First Step Towards Health Insurance' discount (new business only).")
        res["notes"].append("Variants differ in cover (waiting periods, maternity). Compare variants, not just rupees.")
    return _finish(res, val, group_policy, on_date)
