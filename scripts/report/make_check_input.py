#!/usr/bin/env python3
"""Builds the blind checker input for one persona comparison (same layout as data/agent_io/phase456/report_check/<P>_input.json)
from the current reports/. Output: data/agent_io/phase456/report_check_after/<P>_input.json.   .venv/bin/python scripts/report/make_check_input.py"""
import csv, json, re
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
OUT = ROOT / "data/agent_io/phase456/report_check_after"; OUT.mkdir(parents=True, exist_ok=True)
chunks = {}
for p in ("tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire"):
    for l in open(ROOT / f"data/parsed/chunks/{p}.jsonl", encoding="utf-8"):
        c = json.loads(l); chunks[c["chunk_id"]] = c["text"]
sanity = list(csv.DictReader(open(ROOT / "eval/phase456/report_sanity.csv")))
for pid in ("P2", "P4"):
    old = json.load(open(ROOT / f"data/agent_io/phase456/report_check/{pid}_input.json"))
    md = (ROOT / f"reports/{pid}__comparison.md").read_text()
    cited = set()
    for f in (ROOT / "reports").glob(f"{pid}__*.md"):
        cited |= set(re.findall(r"`([a-z_]+:[a-z]+:[^`]+)`", f.read_text()))
    d = {"instructions": old["instructions"], "output_path": f"data/agent_io/phase456/report_check_after/{pid}_flags.json", "comparison_md": md,
         "chunks": {c: chunks[c] for c in sorted(cited) if c in chunks},
         "engine_lines": [{"persona": r["persona"], "policy": r["policy"], "line_type": r["line_type"], "item": r["item"], "status": r["status"],
                           "answer_or_value": r["answer_or_value"], "source": r["source"]} for r in sanity if r["persona"] == pid and r["line_type"] != "need"]}
    json.dump(d, open(OUT / f"{pid}_input.json", "w"), indent=1, ensure_ascii=False)
    print(pid, len(md), "chars,", len(d["chunks"]), "chunks,", len(d["engine_lines"]), "engine lines")
