#!/usr/bin/env python3
"""D1: search each policy's CIS chunks (data/parsed/chunks/<policy>_cis.jsonl, not in the retrieval index) with the frozen BM25 class
for every field that is not_stated in data/params (after the wording corrections) and every item the cost engine returns as unresolved.
Writes eval/phase456/cis_audit.csv (top 3 chunks per item, flag = synonym near a number with a unit, or near NA/nil).
.venv/bin/python scripts/params/audit_cis.py"""
import csv, json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts/retrieval")); sys.path.insert(0, str(Path(__file__).parent))
from bm25 import BM25
from audit_synonyms import SYNONYMS

SYN = dict(SYNONYMS)
SYN["cashless_notice_hours"] = ["cashless", "notify", "at least", "hours", "prior", "intimation", "emergency"]
SYN["room_rent_limit"] = SYN["room_rent_limit"] + ["room"]
ENGINE_ITEMS = ["room_rent_limit", "icu_limit", "co_payment", "deductible", "sub_limits", "maternity_limit", "cashless_notice_hours"]
POLICIES = ("tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire")
UNIT = re.compile(r"\d[\d,\.]*\s*(?:days?|months?|years?|hours?|hrs?|%|per ?cent|percent|rs\.?|inr|lakhs?|lacs?|lac)\b|(?:rs\.?|inr|₹)\s*\d|\b(?:NA|N/A|nil|not applicable)\b|\bup to\b", re.I)
corr = json.load(open(ROOT / "data/params/corrections_phase456.json"))


def flagged(text, words, window=140):
    t = re.sub(r"\s+", " ", text)
    for w in words:
        for m in re.finditer(re.escape(w.lower()), t.lower()):
            if UNIT.search(t[max(0, m.start() - window): m.end() + window]):
                return True
    return False


rows = []
for pol in POLICIES:
    P = json.load(open(ROOT / f"data/params/{pol}.json"))["fields"]
    items = [f for f, v in P.items() if all(e["status"] == "not_stated" for e in v["entries"]) and f not in corr.get(pol, {})]
    items += [i for i in ENGINE_ITEMS if i not in items]
    ch = [json.loads(l) for l in open(ROOT / f"data/parsed/chunks/{pol}_cis.jsonl", encoding="utf-8")]
    bm = BM25([c["text"] for c in ch])
    for f in items:
        words = SYN.get(f, [f.replace("_", " ")])
        for i, sc in bm.top(f.replace("_", " ") + " " + " ".join(words), 3):
            c = ch[i]
            rows.append({"policy": pol, "field": f, "chunk_id": c["chunk_id"], "page": c.get("page_start"), "score": round(sc, 2),
                         "first200": re.sub(r"\s+", " ", c["text"])[:200], "flag": flagged(c["text"], words)})
cc = json.load(open(ROOT / "data/params/corrections_cis_phase456.json")) if (ROOT / "data/params/corrections_cis_phase456.json").exists() else {}
for r in rows:   # decision column: written after reading every flagged row (D1)
    hit = r["field"] in cc.get(r["policy"], {})
    r["decision"] = "VALUE ADDED to corrections_cis_phase456.json" if hit and r["flag"] else ("read; flag is noise or value already in wording" if r["flag"] else "")
with open(ROOT / "eval/phase456/cis_audit.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print(len({(r["policy"], r["field"]) for r in rows}), "items searched;", len(rows), "rows;", sum(r["flag"] for r in rows), "flagged")
