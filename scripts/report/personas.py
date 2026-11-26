"""Personas for the fit reports (from eval/personas.md: P1, P2, P3 and P4) plus the illustrative hospital scenarios.
The persona file states needs but no hospital bills. The bills below are ILLUSTRATIVE INPUTS chosen by the project,
not facts from any policy document; every report says so.
Need kinds (how the status is derived from data/params, see build_reports.py):
  benefit     a benefit the policy may offer      -> covered / covered with conditions / not stated
  restriction a limit or waiting period           -> a stated value means 'covered with conditions' (the restriction applies)
  maternity, si_available (si_available_alt = the second sum insured in extra_sum_insured), children_floater, diabetes are special cases.
`na_label` (optional) is the word printed where the engine cannot price a composition; the default is 'not stated'."""

POLICIES = ("tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire")
NAMES = {"tata_medicare_plus": "Tata AIG Medicare Plus", "care_classic": "Care Classic (Care Health)",
         "niva_reassure": "Niva Bupa ReAssure", "niva_aspire": "Niva Bupa Aspire"}


def bill(room_total, room_days, doctor, meds, other):
    items = [{"name": "room and boarding", "amount": room_total, "category": "room_rent"},
             {"name": "surgeon and doctors' fees", "amount": doctor, "category": "doctor_fees"},
             {"name": "medicines and consumables", "amount": meds, "category": "medicines"},
             {"name": "investigations, OT and other", "amount": other, "category": "other"}]
    return items, room_days


_b_deliv = bill(15000, 3, 40000, 20000, 45000)
_b_ill = bill(32000, 4, 50000, 38000, 30000)
_b_diab = bill(24000, 4, 60000, 50000, 66000)
# Illustrative assumption for every scenario: the room taken is a Single Private A/C Room (the persona does not name a room). Only Care's CIS room rule uses it.
_b_plain = bill(30000, 3, 50000, 20000, 0)
_b_room = bill(60000, 4, 50000, 38000, 30000)     # P3: 15,000 a day for the room

PERSONAS = {
    "P1": {
        "title": "P1: Ananya (28), single, no existing conditions, Bengaluru",
        "ages": [28], "city": "Bengaluru", "sum_insured": 1_000_000, "floater": False, "entry_age": 28, "na_label": "not available",
        "stated_needs": "Rs 10 lakh individual cover; lowest premium; no surprises at claim time (eval/personas.md)",
        "needs": [
            ("a1", "Rs 10 lakh individual sum insured, priced in the rate chart (lowest premium: see the premium tables)", "si_available", "sum_insured_options", ["sum insured", "individual"]),
            ("a2", "Co-payment (no surprises at claim time)", "restriction", "co_payment", ["co-payment", "copayment"]),
            ("a3", "Room-rent limit", "restriction", "room_rent_limit", ["room rent", "room"]),
            ("a4", "Sub-limits on specific treatments", "restriction", "sub_limits", ["sub-limit", "sub limit", "limit"]),
            ("a5", "Initial waiting period before claims start", "restriction", "initial_waiting_days", ["30 days", "waiting"]),
            ("a6", "Pre-existing disease waiting period", "restriction", "pre_existing_waiting_months", ["pre-existing", "waiting"]),
            ("a7", "Cashless intimation rule (notice before or after admission)", "restriction", "claim_intimation_deadlines", ["intimat", "cashless", "notice"]),
        ],
        "scenarios": [
            ("S1", "Illness admission 200 days after the start, 4 nights in a single private A/C room, no pre-existing disease", dict(room_type="single private ac", claim_type="illness", policy_age_days=200), _b_ill),
        ],
    },
    "P2": {
        "title": "P2: Rahul (31) and Meera (29), planning a child in about 2 years, Hyderabad",
        "ages": [31, 29], "city": "Hyderabad", "sum_insured": 1_000_000, "floater": True, "entry_age": 31,
        "stated_needs": "Maternity cover; Rs 10 lakh floater (eval/personas.md)",
        "needs": [
            ("m1", "Maternity cover (delivery expenses)", "maternity", "maternity_limit", ["maternity", "childbirth", "delivery"]),
            ("m2", "Maternity waiting period short enough for a child in about 2 years", "maternity_wait", "maternity_waiting_months", ["maternity", "waiting"]),
            ("m3", "Stated amount limit for maternity", "benefit", "maternity_limit", ["maternity", "limit"]),
            ("m4", "Rs 10 lakh sum insured on a family floater", "si_available", "sum_insured_options", ["sum insured", "floater"]),
            ("m5", "Initial waiting period before claims start", "restriction", "initial_waiting_days", ["30 days", "waiting"]),
            ("m6", "Pre-existing disease waiting period", "restriction", "pre_existing_waiting_months", ["pre-existing", "waiting"]),
            ("m7", "Room-rent limit", "restriction", "room_rent_limit", ["room rent", "room"]),
            ("m8", "Co-payment", "restriction", "co_payment", ["co-payment", "copayment"]),
        ],
        "scenarios": [
            ("S1", "Delivery (maternity) 900 days after the start, 3 nights in hospital", dict(room_type="single private ac", claim_type="maternity", policy_age_days=900, maternity_opted=True), _b_deliv),
            ("S2", "Illness admission 200 days after the start, 4 nights, no pre-existing disease", dict(room_type="single private ac", claim_type="illness", policy_age_days=200), _b_ill),
        ],
    },
    "P3": {
        "title": "P3: a family of four (father 42, mother 39, children 8 and 5), Pune",
        "ages": [42, 39, 8, 5], "city": "Pune", "sum_insured": 1_000_000, "extra_sum_insured": [1_500_000], "floater": True, "entry_age": 42, "na_label": "not available",
        "stated_needs": "floater of Rs 10 lakh to Rs 15 lakh; no room-rent cap (eval/personas.md)",
        "needs": [
            ("f1", "No room-rent cap", "restriction", "room_rent_limit", ["room rent", "room"]),
            ("f2", "Rs 10 lakh sum insured on a family floater", "si_available", "sum_insured_options", ["sum insured", "floater"]),
            ("f3", "Rs 15 lakh sum insured on a family floater", "si_available_alt", "sum_insured_options", ["sum insured", "floater"]),
            ("f4", "Co-payment", "restriction", "co_payment", ["co-payment", "copayment"]),
            ("f5", "Initial waiting period before claims start", "restriction", "initial_waiting_days", ["30 days", "waiting"]),
            ("f6", "Pre-existing disease waiting period", "restriction", "pre_existing_waiting_months", ["pre-existing", "waiting"]),
            ("f7", "Dependent children (8 and 5) on the floater", "children_floater", "sum_insured_options", ["child", "dependent"]),
        ],
        "scenarios": [
            ("S1", "Illness admission 200 days after the start, 4 nights in a suite (room above a single private A/C room, 15,000 a day), no eligible room limit supplied", dict(room_type="suite", claim_type="illness", policy_age_days=200), _b_room),
            ("S2", "The same admission with an illustrative eligible room rent of Rs 10,000 a day supplied as an input (it stands in for the Policy Schedule; it is not a document fact)", dict(room_type="suite", claim_type="illness", policy_age_days=200, schedule={"eligible_room_rent_per_day": 10000}), _b_room),
        ],
    },
    "P4": {
        "title": "P4: Mr Sharma (62) and Mrs Sharma (60), Mr Sharma has type 2 diabetes, Delhi",
        "ages": [62, 60], "city": "Delhi", "sum_insured": 1_000_000, "floater": True, "entry_age": 62,
        "stated_needs": "Rs 10 lakh cover; how long before diabetes-related care is covered; any co-pay (eval/personas.md)",
        "needs": [
            ("d1", "Diabetes-related claims: pre-existing disease waiting period", "diabetes", "pre_existing_waiting_months", ["pre-existing", "diabet"]),
            ("d2", "Diabetes complications under a specific-disease waiting period", "restriction", "specific_disease_waiting_months", ["specific", "waiting"]),
            ("d3", "Co-payment for senior entry ages", "restriction", "co_payment", ["co-payment", "copayment"]),
            ("d4", "Rs 10 lakh sum insured on a floater for two seniors", "si_available", "sum_insured_options", ["sum insured", "floater"]),
            ("d5", "Room-rent limit", "restriction", "room_rent_limit", ["room rent", "room"]),
            ("d6", "Initial waiting period before claims start", "restriction", "initial_waiting_days", ["30 days", "waiting"]),
            ("d7", "Renewal available at older ages", "benefit", "renewal_max_age", ["renew"]),
            ("d8", "Pre- and post-hospitalisation cover", "benefit", "pre_and_post_hospitalisation_days", ["pre-hospitalisation", "post-hospitalisation", "pre hospitalization", "post hospitalization"]),
        ],
        "scenarios": [
            ("S1", "Diabetes-related admission 12 months after the start, 4 nights (pre-existing disease)", dict(room_type="single private ac", claim_type="illness", policy_age_days=365, pre_existing_months=12), _b_diab),
            ("S2", "The same admission 40 months after the start", dict(room_type="single private ac", claim_type="illness", policy_age_days=1218, pre_existing_months=40), _b_diab),
            ("S3", "Other illness 6 months after the start, 3 nights (not pre-existing)", dict(room_type="single private ac", claim_type="illness", policy_age_days=183), _b_plain),
        ],
    },
}
