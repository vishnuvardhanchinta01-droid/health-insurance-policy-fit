"""Agent tools. Every tool takes a dict validated against a JSON schema and returns a JSON-able dict; errors are returned, never raised.
Tools: search_policy, get_params, premium, out_of_pocket, compare, multi_year_cost, break_even. The LLM never does arithmetic: every rupee figure comes from
premium/out_of_pocket/multi_year_cost/break_even results. multi_year_cost and break_even outputs always carry the `assumptions` label (ages rise each year, chart unchanged).
get_params reads data/params/<policy>.json, then data/params/corrections_phase456.json, then data/params/corrections_cis_phase456.json (CIS values come last,
labelled 'CIS summary; wording prevails', and never overwrite a wording value).
"""
import copy
import json
import os
import sys
from pathlib import Path

import jsonschema

ROOT = Path(__file__).resolve().parent.parent.parent
for sub in ("retrieval", "llm", "verify", "cost", "app"):
    sys.path.insert(0, str(ROOT / "scripts" / sub))
sys.path.insert(0, str(ROOT / "scripts"))

POLICIES = ["tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire"]
_cache = {}


def load_params(policy):
    """Wording values, then the phase 4-6 corrections (replace a field), then CIS entries (appended; a not_stated field is replaced)."""
    key = ("params", policy)
    if key in _cache:
        return _cache[key]
    P = json.load(open(ROOT / "data/params" / f"{policy}.json"))["fields"]
    for field, fix in json.load(open(ROOT / "data/params/corrections_phase456.json")).get(policy, {}).items():
        P[field] = copy.deepcopy(fix)
    for field, fix in json.load(open(ROOT / "data/params/corrections_cis_phase456.json")).get(policy, {}).items():
        if field.startswith("_"):
            continue
        usable = [e for e in fix["entries"] if not e.get("uin_mismatch")]
        cur = P.get(field, {"entries": [], "note": ""})
        have = [e for e in cur["entries"] if e["status"] != "not_stated"]
        if usable:
            P[field] = {"entries": have + usable, "note": cur.get("note", "")}
        elif field not in P:
            P[field] = cur
    _cache[key] = P
    return P


def source_label(e):
    return "CIS summary; wording prevails" if "CIS" in str(e.get("source_doc", "")) or ":cis:" in str(e.get("chunk_id", "")) else "wording"


# ---------------- tool implementations ----------------
# How search_policy retrieves: "hyde" (default) is the final system's clause retrieval (one LLM call writes a hypothetical clause, which becomes the
# search query; retrieval/query_rewrite.py method m3). "plain" is the frozen hybrid retrieval on the query text, with no LLM call; tests and the
# stored benchmarks use it (env PFA_AGENT_SEARCH=plain, or method="plain"). If the HyDE call fails, the search falls back to plain and says so.
SEARCH_METHOD = os.environ.get("PFA_AGENT_SEARCH", "hyde")


def search_policy(policy, query, method=None):
    from app.common import chunks, retrieve
    method = method or SEARCH_METHOD
    used = "plain"
    if method == "hyde":
        try:
            from query_rewrite import run_method
            ids = run_method("m3", query, policy, k=5)
            used = "hyde"
        except Exception as e:                       # LLM unavailable or over budget: keep answering on the plain retrieval
            ids = retrieve(query, policy, k=5)
            used = f"plain (HyDE unavailable: {type(e).__name__})"
    else:
        ids = retrieve(query, policy, k=5)
    ch = chunks()
    return {"policy": policy, "query": query, "search": used,
            "passages": [{"chunk_id": i, "page": ch[i]["page_start"], "text": ch[i]["text"].strip()[:1800]} for i in ids if i in ch]}


def get_params(policy, field):
    P = load_params(policy)
    if field not in P:
        return {"error": f"unknown field {field!r}", "fields": sorted(P)}
    entries = [{"value": e.get("value"), "applies_to": e.get("applies_to"), "status": e.get("status"), "chunk_id": e.get("chunk_id"), "page": e.get("page"),
                "quote": e.get("quote"), "source": source_label(e)} for e in P[field]["entries"]]
    return {"policy": policy, "field": field, "entries": entries, "note": P[field].get("note", "")}


def premium_tool(policy, ages, sum_insured, zone=None, city=None, term_years=1, variant=None, assume_eldest_for_care=False):
    from premium import premium
    from validate import InputError
    try:
        r = premium(policy, ages=ages, sum_insured=sum_insured, zone=zone, city=city, term_years=term_years, variant=variant, assume_eldest_for_care=assume_eldest_for_care)
    except InputError as e:
        return {"error": str(e)}
    return {k: r.get(k) for k in ("status", "policy_id", "premium", "reason", "steps", "citations", "assumptions", "notes", "inputs", "gst", "total_with_gst") if k in r}


def oop_tool(policy, bill_items, days_in_hospital, policy_age_days, sum_insured, **kw):
    from oop import out_of_pocket
    from validate import InputError
    try:
        r = out_of_pocket(policy, bill_items, days_in_hospital, policy_age_days, sum_insured, **kw)
    except InputError as e:
        return {"error": str(e)}
    keep = ("exact", "insurer_pays", "person_pays", "headline", "steps", "unresolved", "assumptions", "notes", "status", "reason")
    return {k: r[k] for k in keep if k in r} | {"citations": [s.get("clause") for s in r.get("steps", []) if s.get("clause")]}


def compare(policies, field):
    return {"field": field, "policies": {p: get_params(p, field) for p in policies}}


def _with_label(res):
    """Every multi-year result carries the assumptions label, also not_stated ones (the engine leaves it out of some)."""
    import multiyear
    res = dict(res)
    label = f"ASSUMPTIONS: {multiyear.AS_OF}"
    res["assumptions"] = [label] + [a for a in (res.get("assumptions") or []) if a != label]
    return res


def multi_year_tool(policy, ages, years, sum_insured, zone=None, city=None, variant=None, floater=None, prepaid_term=False):
    import multiyear
    from validate import InputError
    if zone is None and city is None:
        return {"error": "need a zone or a city"}
    a = {k: v for k, v in dict(sum_insured=sum_insured, zone=zone, city=city, variant=variant, floater=floater).items() if v is not None}
    a["prepaid_term"] = prepaid_term
    try:
        r = multiyear.multi_year_cost(policy, ages, years, a)
    except (InputError, ValueError) as e:
        return {"error": str(e)}
    keep = ("status", "policy_id", "years", "mode", "total", "total_with_gst", "per_year", "reason", "assumptions", "citations")
    return _with_label({k: r[k] for k in keep if k in r})


def break_even_tool(policy_a, policy_b, profile, years=3, scenarios=None):
    import multiyear
    from validate import InputError
    if "zone" not in profile and "city" not in profile:
        return {"error": "profile needs a zone or a city"}
    spec = lambda s: {k: v for k, v in s.items() if v is not None}
    try:
        r = multiyear.break_even(spec(policy_a), spec(policy_b), scenarios or [], profile=dict(profile), years=years)
    except (InputError, ValueError, KeyError) as e:
        return {"error": f"{type(e).__name__}: {str(e)[:200]}"}
    for side in ("a", "b"):
        r[side] = {k: v for k, v in r[side].items() if k != "assumptions"}
    return _with_label(r)


# ---------------- registry with JSON schemas ----------------
POL = {"type": "string", "enum": POLICIES}

_POLSPEC = {"type": "object", "properties": {"policy": POL, "variant": {"type": "string"}}, "required": ["policy"], "additionalProperties": False}
_PROFILE = {"type": "object", "properties": {"ages": {"type": "array", "items": {"type": "integer", "minimum": 0, "maximum": 120}, "minItems": 1}, "sum_insured": {"type": "integer", "minimum": 1},
                                             "city": {"type": "string"}, "zone": {"type": "string"}, "entry_age": {"type": "integer", "minimum": 0, "maximum": 120}},
            "required": ["ages", "sum_insured"], "additionalProperties": False}
_SCENARIO = {"type": "object", "properties": {"name": {"type": "string"},
             "bill_items": {"type": "array", "minItems": 1, "items": {"type": "object", "properties": {"name": {"type": "string"}, "amount": {"type": "number", "minimum": 0}, "category": {"type": "string"}},
                                                                      "required": ["name", "amount", "category"], "additionalProperties": False}},
             "days_in_hospital": {"type": "integer", "minimum": 0}, "policy_age_days": {"type": "integer", "minimum": 0},
             "room_type": {"type": "string"}, "claim_type": {"type": "string", "enum": ["illness", "accident", "maternity"]}, "maternity_opted": {"type": "boolean"}, "pre_existing_months": {"type": "integer", "minimum": 0}},
             "required": ["name", "bill_items", "days_in_hospital", "policy_age_days"], "additionalProperties": False}
TOOLS = {
    "search_policy": dict(fn=search_policy, description="Search ONE policy's wording for clauses. Returns up to 5 passages with chunk ids and pages. Use for clause questions.",
                          input_schema={"type": "object", "properties": {"policy": POL, "query": {"type": "string", "minLength": 3}}, "required": ["policy", "query"], "additionalProperties": False}),
    "get_params": dict(fn=get_params, description="Verified policy parameter (waiting periods, co-payment, room rent limit, free look days, etc.) with source (wording or CIS summary) and page. Fields: initial_waiting_days, pre_existing_waiting_months, specific_disease_waiting_months, maternity_waiting_months, maternity_limit, moratorium_months, sum_insured_options, room_rent_limit, icu_limit, co_payment, deductible, sub_limits, restoration, no_claim_bonus, pre_and_post_hospitalisation_days, day_care, domiciliary, ayush, cashless, free_look_days, grace_period_days, renewal_max_age, claim_intimation_deadlines.",
                       input_schema={"type": "object", "properties": {"policy": POL, "field": {"type": "string"}}, "required": ["policy", "field"], "additionalProperties": False}),
    "premium": dict(fn=premium_tool, description="Rate-chart premium (rupees, tax-exclusive, base plan) from the deterministic cost engine. Needs ages, sum_insured and a zone or a city. Tata also needs variant (deductible_2L, deductible_3L, deductible_5L, deductible_10L, deductible_15L, deductible_20L). Zone names: zone1, zone2, zone3 (Aspire also zone4).",
                    input_schema={"type": "object", "properties": {"policy": POL, "ages": {"type": "array", "items": {"type": "integer", "minimum": 0, "maximum": 120}, "minItems": 1},
                                                                    "sum_insured": {"type": "integer", "minimum": 1}, "zone": {"type": "string"}, "city": {"type": "string"},
                                                                    "term_years": {"type": "integer", "minimum": 1, "maximum": 3}, "variant": {"type": "string"},
                                                                    "assume_eldest_for_care": {"type": "boolean"}},
                                  "required": ["policy", "ages", "sum_insured"], "additionalProperties": False}),
    "out_of_pocket": dict(fn=oop_tool, description="How a hospital bill splits between insurer and person (waiting periods, sub-limits, room rent, deductible, co-payment, sum insured cap). bill_items: [{name, amount, category}] with category room_rent, nursing, ot, doctor_fees, medicines, diagnostics or other.",
                          input_schema={"type": "object", "properties": {"policy": POL,
                                        "bill_items": {"type": "array", "minItems": 1, "items": {"type": "object", "properties": {"name": {"type": "string"}, "amount": {"type": "number", "minimum": 0}, "category": {"type": "string"}},
                                                                                                    "required": ["name", "amount", "category"]}},
                                        "days_in_hospital": {"type": "integer", "minimum": 0}, "policy_age_days": {"type": "integer", "minimum": 0}, "sum_insured": {"type": "integer", "minimum": 1},
                                        "room_type": {"type": "string"}, "claim_type": {"type": "string", "enum": ["illness", "accident", "maternity"]}, "entry_age": {"type": "integer", "minimum": 0, "maximum": 120},
                                        "variant": {"type": "string"}, "maternity_opted": {"type": "boolean"},
                                        "sum_insured_used": {"type": "integer", "minimum": 0, "description": "Rupees of the sum insured already claimed this policy year; only the rest is available."},
                                        "pre_existing_months": {"type": "integer", "minimum": 0, "description": "Set only when the claim is for a pre-existing disease: months of continuous cover so far."}},
                                        "required": ["policy", "bill_items", "days_in_hospital", "policy_age_days", "sum_insured"], "additionalProperties": False}),
    "compare": dict(fn=compare, description="One parameter field for several policies side by side (same field names as get_params).",
                    input_schema={"type": "object", "properties": {"policies": {"type": "array", "items": POL, "minItems": 2}, "field": {"type": "string"}}, "required": ["policies", "field"], "additionalProperties": False}),
    "multi_year_cost": dict(fn=multi_year_tool, description="Total base-plan premium over several years from the cost engine (rupees, tax-exclusive; every member is one year older each year, chart unchanged, annual renewal). Needs policy, ages, years, sum_insured and a zone or a city (Tata and Aspire also a variant). Returns total and per-year premiums plus an `assumptions` list: always state those assumptions. prepaid_term=true uses the chart's multi-year discount (Tata, Care only).",
                            input_schema={"type": "object", "properties": {"policy": POL, "ages": {"type": "array", "items": {"type": "integer", "minimum": 0, "maximum": 120}, "minItems": 1}, "years": {"type": "integer", "minimum": 1, "maximum": 10},
                                          "sum_insured": {"type": "integer", "minimum": 1}, "zone": {"type": "string"}, "city": {"type": "string"}, "variant": {"type": "string"}, "floater": {"type": "boolean"}, "prepaid_term": {"type": "boolean"}},
                                          "required": ["policy", "ages", "years", "sum_insured"], "additionalProperties": False}),
    "break_even": dict(fn=break_even_tool, description="Compare TWO policies over several years from the cost engine: total cost (premiums plus the person's share of each scenario bill), which is cheaper, and the single_bill_break_even (the smallest one-off hospital bill, in rupees, at which A stops being cheaper than B). scenarios is optional: [{name, bill_items, days_in_hospital, policy_age_days, ...}], each bill happens once. Returns an `assumptions` list: always state those assumptions.",
                       input_schema={"type": "object", "properties": {"policy_a": _POLSPEC, "policy_b": _POLSPEC, "profile": _PROFILE, "years": {"type": "integer", "minimum": 1, "maximum": 10}, "scenarios": {"type": "array", "items": _SCENARIO}},
                                     "required": ["policy_a", "policy_b", "profile"], "additionalProperties": False}),
}


def tool_specs():
    return [{"name": n, "description": t["description"], "input_schema": t["input_schema"]} for n, t in TOOLS.items()]


def run_tool(name, args):
    """Validate against the schema, run, return (result dict). Validation and engine errors come back as {"error": ...} for the model to read."""
    if name not in TOOLS:
        return {"error": f"unknown tool {name!r}; tools are {sorted(TOOLS)}"}
    try:
        jsonschema.validate(args, TOOLS[name]["input_schema"])
    except jsonschema.ValidationError as e:
        return {"error": f"invalid input: {e.message}"}
    try:
        return TOOLS[name]["fn"](**args)
    except Exception as e:     # a tool bug must not crash the loop; the model sees the message
        return {"error": f"{type(e).__name__}: {str(e)[:200]}"}
