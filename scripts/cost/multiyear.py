"""Multi-year cost and break-even on top of the deterministic premium() and out_of_pocket() engines. No LLM, no arithmetic by a model.

    from multiyear import multi_year_cost, break_even
    spec_a = dict(policy="care_classic")                                   # per-policy extras: variant, schedule (see oop.py), zone, city
    spec_b = dict(policy="niva_reassure")
    prof = dict(ages=[62, 60], sum_insured=1_000_000, city="Delhi", entry_age=62)
    multi_year_cost(spec_a["policy"], [62, 60], 3, dict(sum_insured=1_000_000, city="Delhi"))
    break_even(spec_a, spec_b, scenarios=[...], profile=prof, years=3)

Assumptions, written into every result (`assumptions` list) so no figure is read without them:
  * every member is one year older each year (ages + k in year k+1), so the age band can change;
  * the rate chart is unchanged over the years (no premium revision, no inflation);
  * each year is a fresh 1-year premium (annual renewal). Tenure (multi-year prepaid) discounts are used ONLY when assumptions["prepaid_term"] is True and
    only where the chart states them (Tata 1 to 3 years, Care 1 to 3 years); ReAssure and Aspire state none, so that case is "not_stated";
  * GST: premium() applies the dated config (individual/floater exempt from 22 Sept 2025);
  * each scenario bill happens ONCE inside the period; out-of-pocket comes from out_of_pocket(), policy age at the bill as given in the scenario.
"""
import premium as P
from oop import out_of_pocket

AS_OF = "chart unchanged, every member one year older each year, annual renewal, each scenario bill happens once"


def _ns(reason, **extra):
    return {"status": "not_stated", "reason": reason, "total": None, **extra}


def _prem_kw(a):
    keys = ("city", "zone", "variant", "global_cover", "assume_eldest_for_care", "group_policy", "on_date", "floater")
    return {k: a[k] for k in keys if k in a and a[k] is not None}


def multi_year_cost(policy, ages, years, assumptions=None):
    """Sum of annual base-plan premiums over `years`, every member one year older each year.
    assumptions: dict with sum_insured (required), city or zone, variant (Tata, Aspire), floater, on_date, assume_eldest_for_care (default True, labelled),
    prepaid_term (default False). Returns {status, total, per_year, total_with_gst, assumptions, ...} or status not_stated with a reason."""
    a = dict(assumptions or {})
    if isinstance(years, bool) or not isinstance(years, int) or years < 1:
        raise ValueError(f"years must be a whole number of at least 1, got {years!r}")
    if "sum_insured" not in a:
        return _ns("assumptions must include sum_insured")
    a.setdefault("assume_eldest_for_care", True)
    notes = [f"ASSUMPTIONS: {AS_OF}"]
    if policy == "care_classic" and a["assume_eldest_for_care"]:
        notes.append("ASSUMPTION: Care does not state which member's age prices a floater; the eldest member's age is used")
    kw = _prem_kw(a)
    if a.get("prepaid_term"):
        if policy in ("niva_reassure", "niva_aspire"):
            return _ns(f"{policy}: the rate chart states 1-year premiums only, no tenure discount", assumptions=notes)
        r = P.premium(policy, ages=list(ages), sum_insured=a["sum_insured"], term_years=years, **kw)
        if r["status"] != "ok":
            return _ns(r["reason"], assumptions=notes)
        notes.append(f"tenure discount of the {years}-year term taken from the rate chart (stated in the document); premium() ages Tata members within the term and holds the Care annual rate")
        return {"status": "ok", "policy_id": policy, "years": years, "mode": "prepaid_term", "total": r["premium"], "total_with_gst": r["total_with_gst"], "per_year": None,
                "assumptions": notes + r["assumptions"], "steps": r["steps"], "citations": r["citations"]}
    per_year, gst, cites = [], 0, []
    for k in range(years):
        ages_k = [x + k for x in ages]
        r = P.premium(policy, ages=ages_k, sum_insured=a["sum_insured"], term_years=1, **kw)
        if r["status"] != "ok":
            return _ns(f"year {k + 1} (ages {ages_k}): {r['reason']}", assumptions=notes)
        per_year.append({"year": k + 1, "ages": ages_k, "premium": r["premium"]})
        gst += r["gst"]; cites += r["citations"]
    total = sum(y["premium"] for y in per_year)
    return {"status": "ok", "policy_id": policy, "years": years, "mode": "annual_renewal", "total": total, "total_with_gst": total + gst, "per_year": per_year,
            "assumptions": notes, "citations": cites}


def _oop(spec, profile, sc):
    kw = {k: v for k, v in sc.items() if k not in ("name", "bill_items", "days_in_hospital", "policy_age_days")}
    if spec.get("variant"):
        kw["variant"] = spec["variant"]
    if spec.get("schedule"):
        kw["schedule"] = spec["schedule"]
    return out_of_pocket(spec["policy"], sc["bill_items"], sc["days_in_hospital"], sc["policy_age_days"], profile["sum_insured"],
                         entry_age=profile.get("entry_age", max(profile["ages"])), **kw)


def _cost_one(spec, profile, scenarios, years):
    prem = multi_year_cost(spec["policy"], profile["ages"], years, dict({k: profile[k] for k in ("sum_insured", "city", "zone", "on_date") if k in profile},
                                                                        **{k: spec[k] for k in ("variant", "zone", "city", "floater", "global_cover") if k in spec}))
    if prem["status"] != "ok":
        return dict(policy=spec["policy"], status="not_stated", reason=prem["reason"], total=None)
    rows, oop_total, exact, missing = [], 0, True, None
    for sc in scenarios:
        r = _oop(spec, profile, sc)
        if r["person_pays"] is None:
            missing = f"scenario '{sc.get('name')}': eligibility not resolvable from the documents"; break
        exact = exact and r["exact"]
        oop_total += r["person_pays"]
        rows.append({"scenario": sc.get("name"), "status": r["status"], "person_pays": r["person_pays"], "insurer_pays": r["insurer_pays"], "exact": r["exact"]})
    if missing:
        return dict(policy=spec["policy"], status="not_stated", reason=missing, total=None)
    return dict(policy=spec["policy"], status="ok", premiums=prem["total"], premium_by_year=prem["per_year"], out_of_pocket=oop_total, scenarios=rows,
                total=prem["total"] + oop_total, exact=exact, assumptions=prem["assumptions"])


def single_bill_break_even(spec_a, spec_b, profile, years, bill_policy_age_days=400, claim_type="illness"):
    """Smallest single bill (one 'other'-category item, whole rupees) at which A (premium + out-of-pocket) is no longer cheaper than B.
    Found by integer bisection on the engine itself, not by a formula, so every rule (co-payment, deductible, cap) is included.
    Returns None for the bill if A is not cheaper at a Rs 0 bill, or the lines do not cross up to the sum insured."""
    pa = multi_year_cost(spec_a["policy"], profile["ages"], years, dict({k: profile[k] for k in ("sum_insured", "city", "zone", "on_date") if k in profile}, **{k: spec_a[k] for k in ("variant", "zone", "city") if k in spec_a}))
    pb = multi_year_cost(spec_b["policy"], profile["ages"], years, dict({k: profile[k] for k in ("sum_insured", "city", "zone", "on_date") if k in profile}, **{k: spec_b[k] for k in ("variant", "zone", "city") if k in spec_b}))
    if pa["status"] != "ok" or pb["status"] != "ok":
        return dict(bill=None, reason=(pa if pa["status"] != "ok" else pb)["reason"])

    def diff(b):   # cost of A minus cost of B for one bill of b rupees; negative = A cheaper
        sc = dict(name="single bill", bill_items=[{"name": "bill", "amount": b, "category": "other"}], days_in_hospital=1, policy_age_days=bill_policy_age_days, claim_type=claim_type)
        return (pa["total"] + _oop(spec_a, profile, sc)["person_pays"]) - (pb["total"] + _oop(spec_b, profile, sc)["person_pays"])

    lo, hi = 0, int(profile["sum_insured"])
    base = dict(premium_a=pa["total"], premium_b=pb["total"], years=years)
    if diff(lo) >= 0:
        return dict(bill=None, reason="A is not cheaper than B even with no claim", **base)
    if diff(hi) < 0:
        return dict(bill=None, reason=f"A stays cheaper for every single bill up to the sum insured Rs {hi:,}", **base)
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if diff(mid) < 0:
            lo = mid
        else:
            hi = mid
    return dict(bill=hi, **base)


def break_even(policy_a, policy_b, scenarios, profile=None, years=3):
    """policy_a/policy_b: dict(policy=..., variant=..., schedule=..., zone=...). profile: dict(ages, sum_insured, city or zone, entry_age).
    Total cost over `years` = premiums + the person's out-of-pocket for every scenario bill. Also the single-bill break-even (see single_bill_break_even)."""
    if not profile or "ages" not in profile or "sum_insured" not in profile:
        raise ValueError("profile needs ages and sum_insured")
    a, b = _cost_one(policy_a, profile, scenarios, years), _cost_one(policy_b, profile, scenarios, years)
    out = {"years": years, "a": a, "b": b, "assumptions": [f"ASSUMPTIONS: {AS_OF}"] + a.get("assumptions", [])[1:] + [x for x in b.get("assumptions", [])[1:] if x not in a.get("assumptions", [])]}
    if a["status"] == "ok" and b["status"] == "ok":
        out["cheaper"] = policy_a["policy"] if a["total"] < b["total"] else policy_b["policy"] if b["total"] < a["total"] else "equal"
        out["difference"] = abs(a["total"] - b["total"])
        out["exact"] = a["exact"] and b["exact"]
        if not out["exact"]:
            out["notes"] = ["some out-of-pocket values depend on a Policy Schedule that is not in the documents (unresolved rules skipped): person-pays is a lower bound"]
    out["single_bill_break_even"] = single_bill_break_even(policy_a, policy_b, profile, years)
    return out
