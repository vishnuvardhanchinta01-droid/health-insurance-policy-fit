#!/usr/bin/env python3
"""Phase 4 prep. For each policy x field group: canned queries -> FROZEN retrieval (top-5 per query, xref expansion included) -> one batch file.
An extraction agent sees only that file (instructions, field list, chunks). No LLM here.
  .venv/bin/python scripts/params/params_prep.py [--blind]   (--blind: second-agent files, 12 random fields per policy, dir params_blind)"""
import json, random, sys, os
from pathlib import Path
os.environ.setdefault("HF_HUB_OFFLINE", "1")
sys.path.insert(0, str(Path(__file__).parent))
import frozen_retrieval as fr

ROOT = fr.ROOT
SCHEMA = json.load(open(Path(__file__).parent / "schema.json"))
IO = ROOT / "data/agent_io/phase456"
NAME = {"tata_medicare_plus": "Tata AIG MediCare Plus", "care_classic": "Care Classic", "niva_reassure": "Niva Bupa ReAssure", "niva_aspire": "Niva Bupa Aspire"}
QUERIES = {
 "waiting": ["initial waiting period days from policy start", "pre-existing diseases waiting period months", "specific diseases procedures waiting period list",
             "maternity waiting period months", "maternity new born expenses limit", "moratorium period claims not contested"],
 "limits": ["sum insured options available", "room rent limit per day proportionate deduction", "ICU charges limit", "co-payment percent age zone",
            "deductible", "sub-limits cataract specified diseases limit", "restoration reinstatement recharge of sum insured", "no claim bonus cumulative bonus percent maximum"],
 "process": ["pre-hospitalisation post-hospitalisation days", "day care procedures covered", "domiciliary hospitalisation", "AYUSH treatment",
             "cashless facility intimation hours planned emergency", "free look period days", "grace period renewal premium days", "renewal lifelong maximum age",
             "claim intimation notice days documents submission deadline"],
 "exclusions": ["list of exclusions code", "permanent exclusions not covered", "excluded expenses non-payable items", "specific exclusions waiting period excluded"],
}
INSTR = """You extract structured facts from health-insurance policy text. You see ONLY this file: do not read any other file, do not search the project, do not use the web or your general knowledge of insurance. Text may contain OCR noise.

Task: for each field in "fields", read the chunks and report what the policy states. Use only the chunks.
Rules:
1. Every value must be copied from a chunk. Put a verbatim quote (a contiguous piece of the chunk text, at most 300 characters, copied exactly including punctuation) in "quote" and the chunk's id in "chunk_id". A script checks that the quote is a substring of that chunk.
2. If the chunks do not state the field, give one entry with status "not_stated", value "", quote "" and a short "note".
3. Status: "stated" (plain value), "conditional" (the value depends on a condition, age, plan or event: put it in applies_to), "in_table" (the value is in a schedule or table that is not in the chunks: say where in "note"), "not_stated".
4. Fields with several values (waiting periods per disease group, sub-limits, exclusions codes) get one entry per value.
5. Never compute, convert or guess a number. Copy the figure as written (for example "30 days", "2 years", "5%"). "unit" is one of days, months, years, percent, rupees, text, list_item.
6. "applies_to" says which plan, age group or condition the value applies to ("all" if none).
Output: write ONE JSON file (path given in your task) shaped {"<field>": {"entries": [{"value": "...", "unit": "...", "applies_to": "...", "chunk_id": "...", "quote": "...", "status": "..."}], "note": ""}, ...} with every field of this file and nothing else."""


def build(policy, group, fields, outdir, tag):
    seen, chunks = set(), []
    for q in QUERIES[group]:
        for c in fr.search(f"{NAME[policy]} {q}", policy, k=5):
            if c["chunk_id"] not in seen:
                seen.add(c["chunk_id"]); chunks.append(c)
    items = [{"id": c["chunk_id"], "page": c["page_start"], "text": c["text"].strip()} for c in chunks]
    d = IO / outdir; d.mkdir(parents=True, exist_ok=True)
    json.dump({"instructions": INSTR, "policy": NAME[policy], "fields": {f: SCHEMA["fields"][f]["description"] for f in fields}, "chunks": items},
              open(d / f"{policy}__{tag}.json", "w"), indent=1, ensure_ascii=False)
    return len(items)


def main():
    blind = "--blind" in sys.argv
    if not blind:
        for p in fr.POLICIES:
            for g, fields in SCHEMA["groups"].items():
                print(p, g, build(p, g, fields, "params", g), "chunks")
    else:
        rng = random.Random(7)
        picked = {}
        for p in fr.POLICIES:
            allf = [f for f in SCHEMA["fields"] if f != "key_exclusions_by_code"]
            picked[p] = rng.sample(allf, 12)
            for g, fields in SCHEMA["groups"].items():
                sub = [f for f in fields if f in picked[p]]
                if sub:
                    print(p, g, build(p, g, sub, "params_blind", g), "chunks", len(sub), "fields")
        json.dump(picked, open(IO / "params_blind_picked.json", "w"), indent=1)


main()
