#!/usr/bin/env python3
"""Programmatic checks on reports/ (no LLM):
  1. every chunk id written in a report exists in data/parsed/chunks
  2. every quoted clause is a verbatim substring (whitespace-normalised) of that chunk, and appears in its report file
  3. every rupee figure outside quotes equals an engine output (premium or out_of_pocket recomputed here), a bill input, or the sum insured
  4. every report carries the 'not insurance advice' line
Writes eval/phase456/report_checks.json.   .venv/bin/python scripts/report/check_reports.py"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(Path(__file__).parent))
import build_reports as br
from personas import PERSONAS, POLICIES

norm = br.norm
ch = br.chunk_table()
claims = json.load(open(ROOT / "eval/phase456/report_claims.json"))
res = {"chunk_ids": [0, 0], "quotes_verbatim": [0, 0], "quotes_in_file": [0, 0], "figures": [0, 0], "disclaimer": [0, 0], "failures": []}


def tally(key, ok, msg):
    res[key][1] += 1
    res[key][0] += bool(ok)
    if not ok:
        res["failures"].append(f"{key}: {msg}")


files = sorted(br.REPORTS.glob("*.md"))
texts = {f.name: norm(f.read_text()) for f in files}
for f in files:
    raw = f.read_text()
    for cid in set(re.findall(r"`([a-z_]+:[a-z]+:[^`]+)`", raw)):
        tally("chunk_ids", cid in ch, f"{f.name}: unknown chunk {cid}")
    tally("disclaimer", "not insurance advice" in raw, f.name)
for q in claims["quotes"]:
    cid = q["chunk_id"]
    # the reports write '|' as '/' inside table cells, so compare against the chunk with the same escape
    tally("quotes_verbatim", cid in ch and norm(q["quote"]) in norm(ch[cid]["text"]).replace("|", "/"), f"{q['file']}: {q['quote'][:60]!r} not in {cid}")
    tally("quotes_in_file", norm(q["quote"]) in texts[q["file"]], f"{q['file']}: quote missing from file")

# independent recomputation of every figure the engine can produce
for pid, persona in PERSONAS.items():
    allowed = {0, persona["sum_insured"], *persona.get("extra_sum_insured", [])}
    for p in POLICIES:
        blocks = list(br.premium_block(p, persona)) + [row for _, rows in br.premium_extra_block(p, persona) for row in rows]
        for row in blocks:
            for r in (row["r"], row["r3"]) + (tuple(row["assumed"]) if row["assumed"] else ()):
                if r["status"] == "ok":
                    allowed.add(r["premium"])
        for o in br.oop_block(p, persona):
            r = o["r"]
            allowed.add(r["total_bill"]); allowed.update(i["amount"] for i in o["items"])
            # numbers the engine itself prints inside its step explanations (limits, deductible, amounts left)
            for text in [st["why"] for st in r["steps"]] + r["unresolved"]:
                allowed.update(int(x.replace(",", "")) for x in re.findall(r"Rs ([\d,]*\d)", text))
            for st in r["steps"]:
                for k in ("before", "after"):
                    if st[k] is not None:
                        allowed.add(round(st[k]))
            for k in ("insurer_pays", "person_pays", "insurer_pays_if_covered"):
                if r.get(k) is not None:
                    allowed.add(round(r[k]))
    for f in files:
        if not f.name.startswith(pid):
            continue
        body = re.sub(r"\"[^\"]*\"", "", f.read_text())          # figures inside quotes belong to the document, not to us
        for m in re.finditer(r"Rs ([\d,]*\d)(?![\d,])(?! lakh)", body):
            n = int(m.group(1).replace(",", ""))
            tally("figures", n in allowed, f"{f.name}: Rs {n:,} is not an engine output")
res["summary"] = {k: f"{v[0]}/{v[1]}" for k, v in res.items() if k != "failures"}
json.dump(res, open(ROOT / "eval/phase456/report_checks.json", "w"), indent=1)
print(res["summary"])
for f in res["failures"][:15]:
    print("FAIL", f)
sys.exit(1 if res["failures"] else 0)
