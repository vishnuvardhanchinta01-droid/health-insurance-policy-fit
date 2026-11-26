"""Out-of-pocket engine: how a hospital bill splits between insurer and person. Deterministic, no LLM.

    from oop import out_of_pocket
    r = out_of_pocket("care_classic", bill_items=[{"name": "room", "amount": 30000, "category": "room_rent"}, ...],
                      days_in_hospital=3, policy_age_days=400, sum_insured=1_000_000, entry_age=62,
                      schedule={"eligible_room_rent_per_day": 5000})

Five rules, applied in the order the wordings give (Care 6.1.6, Reassure 7.4):
  0. waiting periods (initial, pre-existing, specific disease, maternity)   -> may exclude the claim
  1. sub-limits on single items
  2. room-rent proportionate deduction (only on the 'associated medical expenses' where the policy says so)
  3. deductible
  4. co-payment
  5. sum-insured cap
Each step records the rule, the amounts before and after, and the clause (chunk id, page, quote).

A value the wording does not state (most limits live in the Policy Schedule, which is not among our documents)
is UNRESOLVED: the rule is not applied and is listed. The result then says exact=False; insurer_pays is an
upper bound and person_pays a lower bound. `schedule` lets the caller supply the values from their own schedule.
"""
import json
import re
from functools import lru_cache
from pathlib import Path

import rules_config as rc
import validate as V

ROOT = Path(__file__).resolve().parent.parent.parent
MONTH_DAYS = 30.4375   # assumption stated in every result that compares months with days


@lru_cache(maxsize=None)
def _params(policy):
    return json.load(open(ROOT / "data/params" / f"{policy}.json"))["fields"]


def param_cite(policy, field, match):
    """Citation from data/params: the first entry of `field` whose value starts with `match`."""
    for e in _params(policy)[field]["entries"]:
        if str(e.get("value", "")).lower().startswith(match.lower()):
            return {"chunk_id": e["chunk_id"], "page": e.get("page"), "quote": e["quote"]}
    raise KeyError(f"{policy}.{field}: no entry starting with {match!r}")


def _step(rule, before, after, why, cite=None, status="applied"):
    return {"rule": rule, "before": round(before, 2) if before is not None else None,
            "after": round(after, 2) if after is not None else None, "status": status, "why": why, "clause": cite}


def _room_rent_step(policy, rr, bill_items, amount, rent_day, limit, differential_billing, steps, cite, src):
    """Compare the room rent per day with the eligible limit; pro-rate the associated medical expenses if above. Returns the new amount."""
    if rent_day <= limit:
        steps.append(_step("room rent", amount, amount, f"room rent Rs {rent_day:,.0f}/day is within the eligible Rs {limit:,.0f}/day{src}", cite, "within limit"))
    elif policy == "care_classic" and not differential_billing:
        steps.append(_step("room rent", amount, amount, "hospital does not follow differential billing: Associate Medical Expenses are not pro-rated (Care 2.2.26 note)", cite, "not triggered"))
    else:
        ame = sum(i["amount"] for i in bill_items if i.get("category") in rr["ame_categories"])
        cut = ame * (1 - limit / rent_day)
        steps.append(_step("room rent", amount, amount - cut,
                           f"rent Rs {rent_day:,.0f}/day > eligible Rs {limit:,.0f}/day{src}; associated medical expenses Rs {ame:,.0f} x {limit:,.0f}/{rent_day:,.0f} -> Rs {cut:,.2f} stays with the person; other items are not reduced", cite))
        amount -= cut
    return amount


def out_of_pocket(policy, bill_items, days_in_hospital, policy_age_days, sum_insured, room_type=None,
                  claim_type="illness", pre_existing_months=None, specific_disease_months=None,
                  entry_age=None, variant=None, schedule=None, sum_insured_used=0, deductible_used=0,
                  differential_billing=True, copay_waived_option=False, ped_cover_reduced=False,
                  maternity_opted=False):
    """bill_items: [{"name", "amount", "category", "sublimit" (optional)}]. category is one of
    room_rent, nursing, ot, doctor_fees (these four are the 'associated medical expenses' where a policy defines them),
    or anything else (medicines, diagnostics, consumables, other). claim_type: illness, accident, maternity.
    pre_existing_months: None if the claim is not for a pre-existing disease, else months of continuous cover so far.
    specific_disease_months: the same for a specifically listed disease/procedure."""
    schedule = schedule or {}
    V.policy(policy)
    if claim_type not in V.CLAIM_TYPES:
        raise V.InputError(f"claim_type must be one of {V.CLAIM_TYPES}, got {claim_type!r}")
    if not bill_items:
        raise V.InputError("bill_items is empty")
    for it in bill_items:
        V.amount(f"bill item '{it.get('name')}' amount", it.get("amount"))
    V.days("days_in_hospital", days_in_hospital); V.days("policy_age_days", policy_age_days)
    V.amount("sum_insured", sum_insured); V.amount("sum_insured_used", sum_insured_used); V.amount("deductible_used", deductible_used)
    for nm, v in (("entry_age", entry_age),):
        if v is not None:
            V.age(nm, v)
    for nm, v in (("pre_existing_months", pre_existing_months), ("specific_disease_months", specific_disease_months)):
        if v is not None:
            V.days(nm, v)
    if variant is not None and policy == "tata_medicare_plus" and variant not in rc.TATA_DEDUCTIBLE:
        raise V.InputError(f"unknown Tata variant {variant!r}; known: {', '.join(rc.TATA_DEDUCTIBLE)}")
    if schedule is not None:
        V.schedule(schedule)
    steps, unresolved, assumptions = [], [], []
    elig_unresolved = False   # True when a waiting period cannot be resolved from the documents
    total = sum(i["amount"] for i in bill_items)
    wait = rc.WAITING[policy]
    months = policy_age_days / MONTH_DAYS
    assumptions.append(f"months are compared with days as 1 month = {MONTH_DAYS} days")
    out = {"policy_id": policy, "total_bill": total, "steps": steps, "unresolved": unresolved, "assumptions": assumptions}

    def finish(status, insurer, exact=True, if_covered=None):
        insurer = None if insurer is None else round(insurer, 2)
        out.update(status=status, insurer_pays=insurer, person_pays=None if insurer is None else round(total - insurer, 2), exact=exact and not unresolved)
        if if_covered is not None:
            out["insurer_pays_if_covered"] = round(if_covered, 2)
        if insurer is not None and not out["exact"] and status == "ok":
            out["insurer_pays_max"], out["person_pays_min"] = out["insurer_pays"], out["person_pays"]
        return out

    # ---------- rule 0: waiting periods ----------
    if claim_type == "maternity":
        m = wait["maternity"]
        if m == "excluded":
            steps.append(_step("maternity", total, 0, "childbirth expenses are an exclusion in this policy (Excl18)", rc.MATERNITY_EXCLUSION[policy], "excluded"))
            return finish("excluded", 0)
        if m == "optional_24":
            if not maternity_opted:
                steps.append(_step("maternity", total, 0, "Maternity & New Born cover is an Optional Benefit and was not opted", param_cite(policy, "maternity_waiting_months", "24"), "excluded"))
                return finish("excluded", 0)
            if months < 24:
                steps.append(_step("maternity", total, 0, f"24-month maternity waiting period not over ({months:.1f} months)", param_cite(policy, "maternity_waiting_months", "24"), "excluded"))
                return finish("excluded", 0)
            if "maternity_limit" not in schedule:
                unresolved.append("maternity limit: 'up to amount specified in the Policy Schedule', amount not in the documents")
        else:
            unresolved.append("maternity: waiting period and limit depend on the Variant and are not in the chunks (M-iracle table)")
            elig_unresolved = True
    if claim_type != "accident":
        days = wait["initial_days"]
        if policy_age_days < days:
            steps.append(_step("initial waiting period", total, 0, f"claim on day {policy_age_days} of the policy, before the {days}-day initial wait ends",
                               param_cite(policy, "initial_waiting_days", "30"), "excluded"))
            return finish("excluded", 0)
        steps.append(_step("initial waiting period", total, total, f"policy age {policy_age_days} days >= {days} days: passed", param_cite(policy, "initial_waiting_days", "30"), "passed"))
    if pre_existing_months is not None:
        need = wait["ped_months_with_cover"] if (ped_cover_reduced and "ped_months_with_cover" in wait) else wait["ped_months"]
        if need is None:
            unresolved.append("pre-existing waiting period: 12/24/36 months 'as per Variant selected'; the variant-to-period table is not in the documents")
            elig_unresolved = True
        elif pre_existing_months < need:
            steps.append(_step("pre-existing waiting period", total, 0, f"{pre_existing_months} months of cover, {need} required",
                               param_cite(policy, "pre_existing_waiting_months", str(need)), "excluded"))
            return finish("excluded", 0)
        else:
            steps.append(_step("pre-existing waiting period", total, total, f"{pre_existing_months} months >= {need}: passed", param_cite(policy, "pre_existing_waiting_months", str(need)), "passed"))
    if specific_disease_months is not None:
        need = wait["specific_months"]
        if need is None:
            unresolved.append("specific-disease waiting period: 24 or 12 months 'as per Variant Selected'; mapping not in the documents")
            elig_unresolved = True
        elif specific_disease_months < need:
            steps.append(_step("specific-disease waiting period", total, 0, f"{specific_disease_months} months of cover, {need} required",
                               param_cite(policy, "specific_disease_waiting_months", str(need)), "excluded"))
            return finish("excluded", 0)
        else:
            steps.append(_step("specific-disease waiting period", total, total, f"{specific_disease_months} months >= {need}: passed", param_cite(policy, "specific_disease_waiting_months", str(need)), "passed"))

    # ---------- rule 1: sub-limits ----------
    amount = float(total)
    tagged = {}
    for it in bill_items:
        if it.get("sublimit"):
            tagged.setdefault(it["sublimit"], 0)
            tagged[it["sublimit"]] += it["amount"]
    for key, spent in tagged.items():
        sl = rc.SUBLIMITS.get(policy, {}).get(key)
        if key in schedule.get("sublimits", {}):
            cap = schedule["sublimits"][key]; cite = {"chunk_id": None, "page": None, "quote": "amount supplied from the caller's Policy Schedule"}
        elif sl:
            cap = sl["amount"]; cite = {"chunk_id": sl["chunk_id"], "page": sl["page"], "quote": sl["quote"]}
        elif key in rc.SUBLIMITS_IN_SCHEDULE.get(policy, []):
            unresolved.append(f"sub-limit '{key}': named in the wording, amount only in the Policy Schedule")
            steps.append(_step(f"sub-limit {key}", amount, amount, "amount is in the Policy Schedule, not in the documents", param_cite(policy, "sub_limits", "Cataract") if key == "cataract" else None, "unresolved"))
            continue
        else:
            continue
        if spent > cap:
            amount -= spent - cap
            steps.append(_step(f"sub-limit {key}", amount + spent - cap, amount, f"billed Rs {spent:,} for '{key}', capped at Rs {cap:,}", cite))
        else:
            steps.append(_step(f"sub-limit {key}", amount, amount, f"billed Rs {spent:,} is within the Rs {cap:,} cap", cite, "within limit"))

    # ---------- rule 2: room-rent proportionate deduction ----------
    rr = rc.ROOM_RULE[policy]
    rent_total = sum(i["amount"] for i in bill_items if i.get("category") == "room_rent")
    rent_day = rent_total / days_in_hospital if days_in_hospital else 0
    if rent_total == 0:
        steps.append(_step("room rent", amount, amount, "no room-rent charge on the bill", None, "not triggered"))
    elif rr["scope"] == "unresolved":
        unresolved.append(f"room-rent limit / proportionate deduction: {rr['why']}")
        steps.append(_step("room rent", amount, amount, rr["why"], {"chunk_id": rr["chunk_id"], "page": rr["page"], "quote": rr["quote"]}, "unresolved"))
    elif "eligible_room_rent_per_day" not in schedule and policy in rc.CIS_ROOM:
        cr = rc.CIS_ROOM[policy]
        if sum_insured < cr["si_threshold"]:
            limit = sum_insured * cr["pct_of_si_per_day_below"]
            cite = {"chunk_id": cr["chunk_id"], "page": cr["page"], "quote": cr["quote_below"]}
            assumptions.append(f"room-rent limit from the CIS summary (wording prevails): {cr['note']}")
            amount = _room_rent_step(policy, rr, bill_items, amount, rent_day, limit, differential_billing, steps, cite, " (from the CIS summary)")
        else:
            cite = {"chunk_id": cr["chunk_id"], "page": cr["page"], "quote": cr["quote_above"]}
            assumptions.append(f"room-rent limit from the CIS summary (wording prevails): {cr['note']}")
            rt = re.sub(r"[^a-z]+", " ", (room_type or "").lower().replace("a/c", "ac")).strip()
            if rt in rc.ROOM_AT_OR_BELOW_SINGLE_PRIVATE_AC:
                steps.append(_step("room rent", amount, amount, f"eligible room is a Single Private A/C Room (CIS summary); the room taken ('{room_type}') is at or below it", cite, "within limit"))
            else:
                why = "the room category taken is not given" if not rt else f"the room taken ('{room_type}') is above a Single Private A/C Room, and the rent of the eligible room is the hospital's tariff, not in the documents"
                unresolved.append(f"room-rent limit: eligible room is a Single Private A/C Room (CIS summary), but {why}")
                steps.append(_step("room rent", amount, amount, f"eligible room is a Single Private A/C Room (CIS summary), but {why}", cite, "unresolved"))
    elif "eligible_room_rent_per_day" not in schedule:
        unresolved.append("room-rent limit: the eligible room rent is in the Policy Schedule (not in the documents); pass schedule={'eligible_room_rent_per_day': ...}")
        steps.append(_step("room rent", amount, amount, "eligible room rent is set in the Policy Schedule", {"chunk_id": rr["chunk_id"], "page": rr["page"], "quote": rr["quote"]}, "unresolved"))
    else:
        limit = schedule["eligible_room_rent_per_day"]
        cite = {"chunk_id": rr["chunk_id"], "page": rr["page"], "quote": rr["quote"]}
        amount = _room_rent_step(policy, rr, bill_items, amount, rent_day, limit, differential_billing, steps, cite, "")

    # ---------- rule 3: deductible ----------
    ded = 0
    ded_cite = None
    if policy == "tata_medicare_plus":
        if variant is None:
            unresolved.append("Tata deductible: depends on the variant (2 to 20 lakh); pass variant=")
        else:
            ded = rc.TATA_DEDUCTIBLE[variant]; ded_cite = rc.TATA_DEDUCTIBLE_CLAUSE
    elif "deductible" in schedule:
        ded = schedule["deductible"]; ded_cite = {"chunk_id": None, "page": None, "quote": "amount supplied from the caller's Policy Schedule (optional benefit)"}
    if ded:
        left = max(0, ded - deductible_used)
        take = min(left, amount)
        amount -= take
        steps.append(_step("deductible", amount + take, amount, f"deductible Rs {ded:,}, Rs {deductible_used:,} already used this year: Rs {take:,.0f} stays with the person", ded_cite))
    elif policy in rc.CIS_NO_DEDUCTIBLE:
        steps.append(_step("deductible", amount, amount, "the CIS summary says no annual aggregate deductible (NA); the wording says 'if applicable' in the Policy Schedule", rc.CIS_NO_DEDUCTIBLE[policy], "not applicable"))
    else:
        steps.append(_step("deductible", amount, amount, "no deductible (optional benefit; none supplied)" if policy != "tata_medicare_plus" else "Tata deductible unresolved", None, "not applicable" if policy != "tata_medicare_plus" else "unresolved"))

    # ---------- rule 4: co-payment ----------
    auto = rc.COPAY_AUTO.get(policy)
    pct, cite = None, None
    if auto and entry_age is not None and entry_age >= auto["entry_age_min"] and not copay_waived_option:
        pct = auto["pct"]; cite = {k: auto[k] for k in ("chunk_id", "page", "quote")}
    if "copay_pct" in schedule:
        if pct is not None:
            unresolved.append("a schedule co-payment AND the age-61 co-payment apply: the wording says 'over and above any other co-payment' but not how they combine")
        else:
            pct = schedule["copay_pct"]; cite = {"chunk_id": None, "page": None, "quote": "percentage supplied from the caller's Policy Schedule"}
    if pct is not None:
        pay = amount * (1 - pct)
        steps.append(_step("co-payment", amount, pay, f"{pct:.0%} co-payment on the admissible amount (assessed after room rent and deductible, as in Care 6.1.6 / Reassure 7.4)", cite))
        amount = pay
    elif auto and entry_age is None:
        unresolved.append("co-payment: needs entry_age (Care: 20% if eldest member was 61 or above at first policy)")
        steps.append(_step("co-payment", amount, amount, "entry age not given", None, "unresolved"))
    elif auto:
        steps.append(_step("co-payment", amount, amount, f"entry age {entry_age} < {auto['entry_age_min']} or waived: no age co-payment; no other co-payment percent is stated in the wording", None, "not triggered"))
    elif policy in rc.CIS_NO_COPAY:
        steps.append(_step("co-payment", amount, amount, "the CIS summary says no co-payment (NA); the wording says 'if applicable' in the Policy Schedule", rc.CIS_NO_COPAY[policy], "not applicable"))
    else:
        unresolved.append("co-payment: the wording states no co-payment percent; a Policy Schedule may show one")
        steps.append(_step("co-payment", amount, amount, "no percent stated in the wording", None, "unresolved"))
    if policy not in rc.ORDER_CLAUSES:
        assumptions.append("order of calculation (room rent, deductible, co-payment, cap) is stated in Care 6.1.6 and Reassure 7.4; this wording does not state an order, so the same order is assumed")

    # ---------- rule 5: sum-insured cap ----------
    assumptions.append("sum-insured cap uses the base sum insured passed in; restoration, bonus and top-up benefits are not modelled")
    left_si = max(0, sum_insured - sum_insured_used)
    cap_cite = rc.SI_CAP[policy]
    if amount > left_si:
        steps.append(_step("sum insured cap", amount, left_si, f"payable Rs {amount:,.0f} exceeds the Rs {left_si:,} sum insured left this year", cap_cite))
        amount = left_si
    else:
        steps.append(_step("sum insured cap", amount, amount, f"within the Rs {left_si:,} sum insured left", cap_cite, "within limit"))
    if elig_unresolved:
        return finish("unresolved_eligibility", None, exact=False, if_covered=amount)
    return finish("ok", amount)
