#!/usr/bin/env python3
"""D1: writes data/params/corrections_cis_phase456.json from values read in eval/phase456/cis_audit.csv (read by eye, see not_stated_open.md).
Every quote must be a verbatim substring (whitespace-normalised) of its CIS chunk or the script stops.   .venv/bin/python scripts/params/build_cis_corrections.py"""
import json, re
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
SRC = "CIS (summary document; the policy wording prevails)"
ch = {}
for p in ("tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire"):
    for l in open(ROOT / f"data/parsed/chunks/{p}_cis.jsonl", encoding="utf-8"):
        c = json.loads(l); ch[c["chunk_id"]] = c
norm = lambda s: re.sub(r"\s+", " ", s).strip()


def E(cid, value, applies, quote, status="stated", **extra):
    c = ch[cid]
    assert norm(quote) in norm(c["text"]), (cid, quote)
    d = {"value": value, "unit": "text", "applies_to": applies, "chunk_id": cid, "page": c["page_start"], "quote": quote, "status": status, "source_doc": SRC}
    d.update(extra)
    return d


care11, care12 = "care_classic:cis:all~11", "care_classic:cis:all~12"
out = {
 "_about": "Values read from the CIS chunks (data/parsed/chunks/<policy>_cis.jsonl), found by scripts/params/audit_cis.py. Wording-based values in data/params/<policy>.json and corrections_phase456.json are never overwritten; these entries are added after them. The CIS is a summary: the policy wording prevails. Entries with uin_mismatch true come from a CIS whose UIN differs from the wording UIN (niva_aspire) and are shown for information only; the cost engine does not use them.",
 "care_classic": {
  "room_rent_limit": {"entries": [
     E(care11, "Up to 1% of SI per day", "Sum Insured below Rs 5 lakh (base plan)", "Up to 1% of SI/day ( for SI<5L)"),
     E(care11, "Single Private A/C Room", "Sum Insured Rs 5 lakh or more (base plan)", "Single Private A/C Room (SI>=5Lac)")],
     "note": "Consistent with the wording (3.1.1~5: limit as stated in the Policy Schedule; 3.2.4: optional upgrade to Single Private AC room for SI < 5 lakh). The CIS gives the base-plan values by Sum Insured."},
  "icu_limit": {"entries": [
     E(care11, "Up to 2% of SI per day", "Sum Insured below Rs 5 lakh (base plan)", "ICU : Up to 2% of SI/day ( for SI<5L)"),
     E(care11, "No limit", "Sum Insured Rs 5 lakh or more (base plan)", "No limit (SI>=5Lac)")],
     "note": "Consistent with the wording (3.1.1~6: 2% of SI per day, or 'no limit', as stated in the Policy Schedule)."},
  "sum_insured_options": {"entries": [
     E("care_classic:cis:all~1", "1L, 2L, 3L, 4L, 5L, 7L, 10L, 15L, 20L, 25L", "base plan", "Sum Insured : 1L \\ 2L \\ 3L \\ 4L \\ 5L \\ 7L \\ 10L \\ 15L \\ 20L\\25L")],
     "note": "Same list as the rate chart columns (page 1)."},
  "cashless_notice_hours": {"entries": [
     E(care12, "within 48 hours (emergency); before 48 hours (planned hospitalization)", "claim intimation, cashless and reimbursement", "within 48 hours (for emergency) and before 48 hours (for planned hospitalization)")],
     "note": "CIS claim-intimation text."},
 },
 "niva_reassure": {
  "co_payment": {"entries": [
     E("niva_reassure:cis:all~8", "NA (no co-payment)", "base policy as summarised in the CIS", "Co-payment – NA")],
     "note": "The wording says a co-payment 'if applicable' as specified in the Policy Schedule (clause 7.4); the CIS says NA. Not a contradiction, but the wording would prevail if a schedule showed one."},
  "deductible": {"entries": [
     E("niva_reassure:cis:all~8", "NA (no annual aggregate deductible)", "base policy as summarised in the CIS", "Annual Aggregate Deductible - NA")],
     "note": "The wording says a deductible 'if applicable' (clause 7.4); the CIS says NA."},
 },
 "niva_aspire": {
  "room_rent_limit": {"entries": [
     E("niva_aspire:cis:all~6", "Up to Single Private Room for Gold variant; up to Sum Insured for all other variants", "room type capping, by variant", "Room Type Capping: Up to Single Private Room for Gold variant and Up to Sum Insured for all other variants",
       status="conditional", uin_mismatch=True)],
     "note": "DISAGREEMENT RISK: the Aspire CIS (UIN NBHHLIP26042V022526) is not the wording's UIN (NBHHLIP26049V022526). The wording (6.2.4, 4.1.18) says the eligible room category is in the Policy Schedule and charges a co-payment for a higher category. Both are recorded; the wording prevails and the engine does not use this value."},
 },
}
json.dump(out, open(ROOT / "data/params/corrections_cis_phase456.json", "w"), indent=1, ensure_ascii=False)
print("ok", sum(len(f["entries"]) for p in out if not p.startswith("_") for f in out[p].values()), "entries, all quotes verbatim")
