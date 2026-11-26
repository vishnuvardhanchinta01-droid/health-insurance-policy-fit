#!/usr/bin/env python3
"""Every clause the cost engine cites must exist, and every quote must be a verbatim piece of that chunk.
Checks (a) each quote in scripts/cost/rules_config.py, (b) each data/params citation the engine can emit,
(c) the rate-table counts. Whitespace is normalised before comparing (chunk text keeps PDF line breaks).
Run:  .venv/bin/python tests/cost/test_citations.py"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "cost"))
import rules_config as rc
from oop import param_cite

POLICIES = ("tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire")
norm = lambda t: re.sub(r"\s+", " ", t).strip()
CHUNKS = {}
for p in POLICIES:
    for line in open(ROOT / "data/parsed/chunks" / f"{p}.jsonl", encoding="utf-8"):
        c = json.loads(line)
        CHUNKS[c["chunk_id"]] = norm(c["text"])
fails = []
n = 0


def check_quote(where, chunk_id, quote, page=None):
    global n
    n += 1
    if chunk_id not in CHUNKS:
        fails.append(f"{where}: chunk {chunk_id} not found"); return
    if norm(quote) not in CHUNKS[chunk_id]:
        fails.append(f"{where}: quote not verbatim in {chunk_id}: {quote[:70]!r}")


def walk(where, obj):
    if isinstance(obj, dict):
        if obj.get("chunk_id") and obj.get("quote"):
            check_quote(where, obj["chunk_id"], obj["quote"])
        if obj.get("definition_chunk") and obj.get("definition_quote"):
            check_quote(where + " (definition)", obj["definition_chunk"], obj["definition_quote"])
        for k, v in obj.items():
            walk(f"{where}.{k}", v)


for name in ("FLOATER_AGE", "ORDER_CLAUSES", "ROOM_RULE", "MATERNITY_EXCLUSION", "COPAY_AUTO", "SUBLIMITS", "SI_CAP"):
    walk(name, getattr(rc, name))
check_quote("TATA_DEDUCTIBLE_CLAUSE", rc.TATA_DEDUCTIBLE_CLAUSE["chunk_id"], rc.TATA_DEDUCTIBLE_CLAUSE["quote"])

# Reassure zone clause is not a chunk: check on the stripped page text
z = rc.ZONES["niva_reassure"]
name, page = z["stripped_page"]
page_text = ""
for line in open(ROOT / f"data/parsed/stripped/{name}.jsonl", encoding="utf-8"):
    d = json.loads(line)
    if d["page"] == page:
        page_text = norm(d["text"])
n += 1
if norm(z["quote"]) not in page_text:
    fails.append("ZONES.niva_reassure quote not on stripped page")

# every param-based waiting-period citation the engine can emit
for pol, w in rc.WAITING.items():
    for field, val in (("initial_waiting_days", "30"), ("pre_existing_waiting_months", w["ped_months"]), ("specific_disease_waiting_months", w["specific_months"])):
        if val is None:
            continue
        c = param_cite(pol, field, str(val))
        check_quote(f"param {pol}.{field}", c["chunk_id"], c["quote"])
c = param_cite("care_classic", "pre_existing_waiting_months", "24"); check_quote("param care ped 24", c["chunk_id"], c["quote"])
c = param_cite("care_classic", "maternity_waiting_months", "24"); check_quote("param care maternity", c["chunk_id"], c["quote"])
c = param_cite("care_classic", "sub_limits", "Cataract"); check_quote("param care cataract", c["chunk_id"], c["quote"])

# the 'schedule only' values named in the config really are 'not stated' / 'in_table' in data/params
care = json.load(open(ROOT / "data/params/care_classic.json"))["fields"]
assert care["deductible"]["entries"][0]["status"] == "in_table"
tata = json.load(open(ROOT / "data/params/tata_medicare_plus.json"))["fields"]
assert tata["room_rent_limit"]["entries"][0]["status"] == "not_stated"
assert tata["co_payment"]["entries"][0]["status"] == "not_stated"

for f in fails:
    print("FAIL", f)
print(f"{n - len(fails)}/{n} citation checks passed")
sys.exit(1 if fails else 0)
