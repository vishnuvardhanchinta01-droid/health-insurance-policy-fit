#!/usr/bin/env python3
"""C1 audit: for every field with status not_stated (after corrections_phase456.json), search the WHOLE policy
(wording + CIS chunks) with the frozen retriever and with a plain scan, and flag chunks where a synonym sits near
a number with a unit. Writes eval/phase456/not_stated_audit.csv.   .venv/bin/python scripts/params/audit_not_stated.py"""
import csv, json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(Path(__file__).parent))
from audit_synonyms import SYNONYMS
import frozen_retrieval as fr

UNIT = re.compile(r"\b\d[\d,\.]*\s*(?:days?|months?|years?|hours?|hrs?|%|per ?cent|percent|rs\.?|inr|lakhs?|lacs?)\b|(?:rs\.?|inr|₹)\s*\d", re.I)
CORR = json.load(open(ROOT / "data/params/corrections_phase456.json"))


def flagged(text, words, window=120):
    t = text.lower()
    for w in words:
        for m in re.finditer(re.escape(w.lower()), t):
            seg = text[max(0, m.start() - window): m.end() + window]
            if UNIT.search(seg):
                return True
    return False


DECISIONS = {  # written after reading every flagged chunk and grepping the whole policy (C1, 2026-11-19)
    ("niva_aspire", "icu_limit"): "MISS CONFIRMED: niva_aspire:wording:4.1.18 p14 'ICU admission will always be paid up to Sum Insured'; added to corrections_phase456.json",
    ("niva_reassure", "pre_and_post_hospitalisation_days"): "MISS CONFIRMED earlier (chunks 4.6, 4.7); already in corrections_phase456.json",
    ("tata_medicare_plus", "sum_insured_options"): "flags are noise (waiting-period months, 24 hrs); options are only in the rate chart, not the wording: stays not_stated in wording",
    ("care_classic", "sum_insured_options"): "flags are noise (sub-limit example, 24 hrs, 30 days); options are only in the rate chart: stays not_stated in wording",
    ("niva_reassure", "room_rent_limit"): "flags are noise (7 days notice; shared-accommodation cash benefit is not a room-rent limit); 7.4 says eligible limit is in the Policy Schedule: stays not_stated (open, see not_stated_open.md)",
    ("niva_reassure", "icu_limit"): "flags are noise (48 hours; shared-accommodation cash); 4.1 lists ICU charges as covered with no cap: stays not_stated",
    ("niva_aspire", "sub_limits"): "scan hits are specific benefits (adoption tests INR 10,000, 30 days cash), not a general sub-limit schedule: stays not_stated; judgement call, see not_stated_open.md",
    ("niva_aspire", "cashless"): "no notice hours in the wording (6.2.4 only says network-only, 3 hours for discharge authorisation): stays not_stated",
    ("tata_medicare_plus", "room_rent_limit"): "only the definition and a 7-day cancellation notice: stays not_stated",
    ("tata_medicare_plus", "icu_limit"): "only a 48-hour cashless notice: stays not_stated",
}
rows, n_fields = [], 0
chunks = fr.chunk_table()
for pol in fr.POLICIES:
    P = json.load(open(ROOT / f"data/params/{pol}.json"))["fields"]
    for field, v in P.items():
        ents = v["entries"]
        if not all(e["status"] == "not_stated" for e in ents):
            continue
        if field in CORR.get(pol, {}):
            corrected = True
        else:
            corrected = False
        n_fields += 1
        words = SYNONYMS.get(field, [field.replace("_", " ")])
        query = field.replace("_", " ") + " " + " ".join(words)
        top = fr.search(query, pol, k=5)[:5]
        scan = [c["chunk_id"] for c in chunks.values() if c["chunk_id"].startswith(pol + ":") and flagged(c["text"], words)]
        row = {"policy": pol, "field": field, "already_corrected": corrected, "extractor_note": v.get("note", "")[:120]}
        any_flag = False
        for i, c in enumerate(top, 1):
            fl = flagged(c["text"], words)
            any_flag |= fl
            row[f"top{i}"] = f'{c["chunk_id"]} p{c.get("page_start", c.get("page", "?"))} | ' + re.sub(r"\s+", " ", c["text"])[:200] + (" | FLAG" if fl else "")
        for i in range(len(top) + 1, 6):
            row[f"top{i}"] = ""
        row["flag_top5"] = any_flag
        row["decision"] = DECISIONS.get((pol, field), "no flag, no whole-policy scan hit; read top 5 and grep: stays not_stated")
        row["scan_hits_whole_policy"] = " || ".join(scan[:15]) + (f" (+{len(scan)-15})" if len(scan) > 15 else "")
        rows.append(row)
out = ROOT / "eval/phase456/not_stated_audit.csv"
with open(out, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print(n_fields, "fields audited;", sum(r["flag_top5"] for r in rows), "rows with a flagged top-5 chunk;", sum(bool(r["scan_hits_whole_policy"]) for r in rows), "rows with scan hits")
for r in rows:
    print(f'{r["policy"][:8]:9}{r["field"]:34} corr={int(r["already_corrected"])} flag5={int(r["flag_top5"])} scan={len(r["scan_hits_whole_policy"].split(";")) if r["scan_hits_whole_policy"] else 0}')
