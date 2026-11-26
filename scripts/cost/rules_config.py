"""Rules the cost engine uses that are NOT in the rate CSVs. Dated config, no logic.

Every document-based fact carries (chunk_id, page, quote). tests/cost/test_citations.py checks that
each quote is a verbatim piece of that chunk, so a typo here cannot pass silently.
Facts that come from the project owner (GST) say so in `source`; they are not from the policy documents.
"""
from datetime import date

CONFIG_VERSION = "2026-11-19"

# --- tax (project config, see CLAUDE.md "Hard rules") -------------------------------------------
# Rate charts are tax-exclusive. GST on individual health premiums is exempt from 22 Sept 2025;
# group policies stay at 18%. The engine never adds GST unless it is asked for the group case.
def _load_dated_rules():
    """data/rules/dated_rules.json holds the non-document rules with dates; GST below is built from it (same shape as before)."""
    import json
    from pathlib import Path
    doc = json.load(open(Path(__file__).resolve().parent.parent.parent / "data/rules/dated_rules.json", encoding="utf-8"))
    return {r["name"]: r for r in doc["rules"]}


DATED = _load_dated_rules()
GST = {
    "source": "project config (data/rules/dated_rules.json; owner's CLAUDE.md rules), not from the policy documents",
    "individual_exempt_from": date.fromisoformat(DATED["gst_individual_health_premium_rate"]["effective_from"]),
    "individual_rate_before": DATED["gst_individual_health_premium_rate_before"]["value"],
    "individual_rate_after": DATED["gst_individual_health_premium_rate"]["value"],
    "group_rate": DATED["gst_group_health_premium_rate"]["value"],
}

# --- zones: city -> zone per policy -------------------------------------------------------------
# Only the cities the two personas live in are mapped; any other city returns "not stated" (caller can pass zone=).
ZONES = {
    "care_classic": {
        "doc": "rate_chart", "page": 1,
        "loading": {"zone1": 0.35, "zone2": 0.20, "zone3": 0.0},   # on top of the Zone 3 base grid
        "cities": {"zone1": ["delhi", "mumbai", "gurgaon", "noida", "ghaziabad", "faridabad", "thane", "ahmedabad", "surat"],
                   "zone2": ["bangalore", "bengaluru", "pune", "nasik"]},
        "default": "zone3",   # "Rest of India"
        "source_file": "data/parsed/rules/care_classic.json (zonal_loading, from rate_chart.pdf p1)",
    },
    "niva_reassure": {
        "doc": "wording", "page": 36,
        "cities": {"zone1": ["delhi", "mumbai", "navi mumbai", "thane", "gujarat"],
                   "zone2": ["pune", "ludhiana", "jaipur", "nasik", "hyderabad", "kolkata"]},
        "default": "zone3",
        "chunk_id": None,   # clause 8.28 is not in the chunk files; the quote is checked on the stripped page text
        "stripped_page": ("niva_reassure_wording", 36),
        "quote": "Zone 2: Pune, Ludhiana, Jaipur, Nasihk, Hyderabad, Kolkata",
        "source_file": "data/parsed/stripped/niva_reassure_wording.jsonl page 36 (clause 8.28 Zonal pricing)",
    },
    "niva_aspire": {
        "doc": "rate_chart", "page": 82,
        "cities": {"zone1": ["delhi", "nasik", "surat", "vadodara", "gurugram", "noida", "ghaziabad", "faridabad"],
                   "zone2": ["kolkata", "mumbai", "thane", "palghar"],
                   "zone3": ["hyderabad", "chennai", "jaipur", "amritsar"],
                   "zone4": ["bengaluru", "pune"]},
        "default": "zone4",   # "Rest of India"
        "source_file": "data/parsed/rules/niva_aspire.json (zones, rate_chart.pdf annexure)",
    },
    "tata_medicare_plus": {"doc": "rate_chart", "page": 1, "all_zones": True,
                           "note": "one rate for all of India; the chart has no zone"},
}

# --- Tata discounts (rate_chart.pdf p1, worked examples p3-4) -----------------------------------
TATA = {
    "doc": "rate_chart", "page": 1,
    "term_discount": {1: 0.0, 2: 0.05, 3: 0.10},
    "floater_discount": {1: 0.0, 2: 0.20, 3: 0.28, "more": 0.32},
    "global_cover_loading": 0.10,
    "rounding": "nearest rupee (examples on p3: 5180.8 shown as 5,181)",
    "source_file": "data/parsed/rules/tata_medicare_plus.json",
}

# --- Care multi-year (rate_chart.pdf) -----------------------------------------------------------
CARE_TENURE = {"d1": 0.075, "d2": 0.10, "doc": "rate_chart", "page": 1,
               "formula": "2 years = y1 + y2*(1-d1); 3 years = y1 + y2*(1-d1) + y3*(1-d2)",
               "source_file": "data/parsed/rules/care_classic.json (tenure_discount)"}

# --- floater age basis ----------------------------------------------------------------------------
# What each document says about which age prices a floater.
FLOATER_AGE = {
    "niva_reassure": {"basis": "eldest", "chunk_id": "niva_reassure:wording:8.16", "page": 35,
                      "quote": "The reference of age for calculating the premium for Family Floater Policies shall be the age of the eldest Insured Person."},
    "niva_aspire": {"basis": "eldest", "chunk_id": "niva_aspire:wording:6.2.3", "page": 27,
                    "quote": "For Floater plan, the age of eldest insured person will be considered for calculating the premium."},
    "care_classic": {"basis": None, "note": "wording and rate chart do not state which member's age prices a floater"},
    "tata_medicare_plus": {"basis": "sum_of_individuals", "doc": "rate_chart", "page": 3,
                           "note": "chart gives per-person rates; floater = sum of each person's rate, then the floater discount (illustration A)"},
}

# --- claim-assessment rules (out of pocket) -----------------------------------------------------
# Each rule: where it comes from. Numbers that live in data/params are read from there by field name.
ORDER_CLAUSES = {   # the documents that state the order of calculation
    "care_classic": {"chunk_id": "care_classic:wording:6.1.6", "page": 26,
                     "quote": "(iii) Co-payment (if applicable) shall be applicable on the admissible claim amount payable by the Company."},
    "niva_reassure": {"chunk_id": "niva_reassure:wording:7.4~1", "page": 30,
                      "quote": "iii. Co-payment (if applicable) as specified in the Policy Schedule shall be applicable on the amount payable by Us."},
}

# Room-rent proportionate deduction: scope and formula as the document states.
ROOM_RULE = {
    "care_classic": {"scope": "associate_medical_expenses", "differential_billing_note": True,
                     "chunk_id": "care_classic:wording:3.1.1~5", "page": 9,
                     "quote": "shall bear the ratable proportion of the total Associate Medical Expenses",
                     "definition_chunk": "care_classic:wording:2.2.26",
                     "definition_quote": "Room, boarding, nursing and operation theatre expenses as charged by the Hospital",
                     "ame_categories": ["room_rent", "nursing", "ot", "doctor_fees"]},
    "niva_aspire": {"scope": "associate_medical_expenses", "differential_billing_note": False,
                    "chunk_id": "niva_aspire:wording:6.2.4~1", "page": 28,
                    "quote": "(Eligible Room Rent limit / Room Rent actually incurred) * total Associated Medical Expenses",
                    "definition_chunk": "niva_aspire:wording:6.2.4~1",
                    "definition_quote": "Associated Medical Expenses shall include Room Rent, nursing charges, Medical Practitioners",
                    "ame_categories": ["room_rent", "nursing", "ot", "doctor_fees"]},
    "niva_reassure": {"scope": "unresolved",
                      "why": "clause 7.4(d)(i) says Associated Medical Expenses are pro-rated 'in accordance with Section 4.1', but the wording gives no formula or definition of the expenses and the eligible limit is in the Policy Schedule",
                      "chunk_id": "niva_reassure:wording:7.4~1", "page": 30,
                      "quote": "the Associated Medical Expenses payable shall be pro-rated as per the applicable limits"},
    "tata_medicare_plus": {"scope": "unresolved",
                           "why": "the wording defines Room Rent but states no room-rent limit and no proportionate deduction",
                           "chunk_id": "tata_medicare_plus:wording:1.i.37", "page": 6,
                           "quote": "Room Rent means the amount charged by a Hospital towards Room and Boarding expenses"},
}

# Waiting periods that the engine applies. field = key in data/params/<policy>.json; match = start of the entry value.
WAITING = {
    "tata_medicare_plus": {"initial_days": 30, "ped_months": 36, "specific_months": 24, "maternity": "excluded"},
    "care_classic":       {"initial_days": 30, "ped_months": 36, "ped_months_with_cover": 24, "specific_months": 24, "maternity": "optional_24"},
    "niva_reassure":      {"initial_days": 30, "ped_months": 36, "specific_months": 24, "maternity": "excluded"},
    "niva_aspire":        {"initial_days": 30, "ped_months": None, "specific_months": None, "maternity": "variant"},
}
MATERNITY_EXCLUSION = {
    "tata_medicare_plus": {"chunk_id": "tata_medicare_plus:wording:3.Excl18", "page": 12,
                           "quote": "Medical treatment expenses traceable to childbirth (including complicated deliveries and caesarean sections"},
    "niva_reassure": {"chunk_id": "niva_reassure:wording:6.Excl18", "page": 25,
                      "quote": "Medical treatment expenses traceable to childbirth (including complicated deliveries and caesarean sections"},
}

# Care's 20% co-payment for entry age 61+ (data/params care_classic co_payment, chunk care_classic:wording:3~2).
COPAY_AUTO = {
    "care_classic": {"pct": 0.20, "entry_age_min": 61, "chunk_id": "care_classic:wording:3~2", "page": 7,
                     "quote": "is 61 Years or above, such Insured Person or all Insured Person (in case of Floater) shall bear a Co-payment of 20% per Claim",
                     "waiver_chunk": "care_classic:wording:3.2.3"},
}

# Numeric sub-limits stated in the wording (per claim item). key = bill item `sublimit` tag.
SUBLIMITS = {
    "niva_reassure": {
        "emergency_ambulance": {"amount": 2000, "per": "hospitalization", "chunk_id": "niva_reassure:wording:Annexure I~1", "page": 37,
                               "quote": "Rs.2,000 per hospitalization"},
    },
}
# Sub-limits that exist but whose amount is only in the Policy Schedule (-> unresolved).
SUBLIMITS_IN_SCHEDULE = {
    "care_classic": ["cataract", "knee_replacement", "hernia", "hysterectomy", "bph", "renal_stones", "cancer", "bone_fracture"],
}

# Tata's deductible is the variant name in the rate chart ("Deductible Amount (Rs.): 2 Lac").
TATA_DEDUCTIBLE = {"deductible_2L": 200000, "deductible_3L": 300000, "deductible_5L": 500000,
                   "deductible_10L": 1000000, "deductible_15L": 1500000, "deductible_20L": 2000000}
TATA_DEDUCTIBLE_CLAUSE = {"chunk_id": "tata_medicare_plus:wording:Preamble", "page": 2,
                          "quote": "will only begin when the deductible is exceeded"}

# Sum-insured cap: the clause that makes the sum insured the insurer's maximum.
SI_CAP = {
    "care_classic": {"chunk_id": "care_classic:wording:3~1", "page": 6,
                     "quote": "shall not exceed the Sum Insured as mentioned in the policy schedule"},
    "tata_medicare_plus": {"chunk_id": "tata_medicare_plus:wording:Preamble", "page": 2,
                           "quote": "Our liability in aggregate to make payment in respect of any and all Benefits shall belimited to the Sum Insured"},
    "niva_reassure": {"chunk_id": "niva_reassure:wording:3.2.22", "page": 7,
                      "quote": "Our maximum, total and cumulative liability for all claims during the Policy Year in respect of the Insured Person will be Sum Insured"},
    "niva_aspire": {"chunk_id": "niva_aspire:wording:4", "page": 6,
                    "quote": "A limit or Sum Insured is our maximum liability"},
}

# --- values read from the CIS summary (data/params/corrections_cis_phase456.json; the wording prevails) ---------
# Care Classic CIS p9: base-plan room limit by Sum Insured. SI below 5 lakh: up to 1% of SI per day; 5 lakh or more: Single Private A/C Room.
CIS_SOURCE = "CIS (summary document; the policy wording prevails)"
CIS_ROOM = {
    "care_classic": {"si_threshold": 500_000, "pct_of_si_per_day_below": 0.01,
                     "chunk_id": "care_classic:cis:all~11", "page": 9,
                     "quote_below": "Up to 1% of SI/day ( for SI<5L)",
                     "quote_above": "Single Private A/C Room (SI>=5Lac)",
                     "note": "base plan; the optional Room Rent & ICU Modification benefit is not modelled"},
}
# Room categories at or below Single Private A/C Room (so within a Single Private A/C limit). Anything else is unresolved.
ROOM_AT_OR_BELOW_SINGLE_PRIVATE_AC = {"shared", "twin sharing", "semi private", "general ward", "single private", "single private ac"}
# ReAssure CIS p8: "Co-payment – NA" and "Annual Aggregate Deductible - NA".
CIS_NO_COPAY = {"niva_reassure": {"chunk_id": "niva_reassure:cis:all~8", "page": 8, "quote": "Co-payment – NA"}}
CIS_NO_DEDUCTIBLE = {"niva_reassure": {"chunk_id": "niva_reassure:cis:all~8", "page": 8, "quote": "Annual Aggregate Deductible - NA"}}
