"""Synonyms used by audit_not_stated.py to look for values the extractor recorded as 'not_stated'.
Small, hand-written lists; a chunk is flagged when one of the words sits near a number with a unit."""
SYNONYMS = {
    "maternity_waiting_months": ["maternity", "childbirth", "delivery", "pregnancy", "waiting period maternity"],
    "maternity_limit": ["maternity", "delivery", "childbirth", "new born", "newborn", "pregnancy"],
    "sum_insured_options": ["sum insured", "sum insured options", "available sum insured", "Rs", "lakh", "lacs"],
    "room_rent_limit": ["room rent", "room", "accommodation", "boarding", "per day", "proportionate", "eligible room"],
    "icu_limit": ["ICU", "intensive care", "ICCU", "critical care", "per day"],
    "co_payment": ["co-payment", "co-pay", "copayment", "co payment", "share of claim", "percent of claim", "voluntary co-pay"],
    "deductible": ["deductible", "threshold", "aggregate deductible", "voluntary deductible"],
    "pre_and_post_hospitalisation_days": ["pre-hospitalization", "pre-hospitalisation", "post-hospitalization", "post-hospitalisation", "pre hospitalisation", "days preceding", "days following"],
    "sub_limits": ["sub-limit", "sub limit", "sublimit", "capped", "up to", "maximum limit", "per illness", "per eye", "per cataract"],
    "cashless": ["cashless", "intimation", "prior intimation", "hours", "planned hospitalization", "emergency hospitalization", "network provider"],
    "restoration": ["restoration", "restore", "recharge", "reinstatement", "reset", "exhausted sum insured", "re-instatement"],
}
