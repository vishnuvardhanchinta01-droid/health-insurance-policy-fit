#!/usr/bin/env python3
"""B1 tests: cross-reference graph (data/parsed/xref_edges.csv).

  1. every resolved edge points at a chunk of the SAME policy that exists; no self edges
  2. known cases: Care International Second Opinion (3.2.6) -> Clause 3.1.4; Tata domiciliary (2.B6) -> Section 1 and
     -> the definition 1.i.14 (Domiciliary Hospitalization)
  3. Aspire's stale numbers ("Clause 2.1.37 for Reasonable and Customary Charges", the definition is 2.1.39) are re-routed by name
  4. unresolved rate of internal references is below 10%, and every unresolved edge has a stated reason
  5. the pattern finder works on made-up sentences (it can fail)

Run from the project folder:  .venv/bin/python tests/index/test_xref_graph.py
"""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "index"))
import xref_graph as X  # noqa: E402


def run_checks():
    ids = {json.loads(l)["chunk_id"] for p in X.POLICIES for l in open(ROOT / "data" / "parsed" / "chunks" / f"{p}.jsonl")}
    edges = list(csv.DictReader(open(ROOT / "data" / "parsed" / "xref_edges.csv")))
    ok = True
    for e in edges:
        if e["resolved"] == "yes":
            if e["dst_chunk"] not in ids or e["dst_chunk"].split(":")[0] != e["src_chunk"].split(":")[0]:
                print("FAIL: bad target", e); ok = False
            if e["dst_chunk"].split("~")[0] == e["src_chunk"].split("~")[0]:
                print("FAIL: self edge", e); ok = False
        elif e["resolved"] == "no" and not e["note"]:
            print("FAIL: unresolved edge without a reason", e); ok = False
    have = {(e["src_chunk"], e["dst_chunk"]) for e in edges if e["resolved"] == "yes"}
    for s, d in [("care_classic:wording:3.2.6", "care_classic:wording:3.1.4~1"),
                 ("tata_medicare_plus:wording:2.B6", "tata_medicare_plus:wording:1"),
                 ("tata_medicare_plus:wording:2.B6", "tata_medicare_plus:wording:1.i.14")]:
        if (s, d) not in have:
            print("FAIL: known case missing:", s, "->", d); ok = False
    stale = {(e["src_chunk"], e["dst_chunk"]) for e in edges if e["method"] == "title_corrected"}
    for s_, d_ in [("niva_aspire:wording:4.1.20", "niva_aspire:wording:2.1.39"), ("niva_aspire:wording:5.2.6", "niva_aspire:wording:2.1.39")]:
        if (s_, d_) not in stale:
            print("FAIL: Aspire's stale 'Clause 2.1.37 for Reasonable and Customary Charges' was not re-routed by name to 2.1.39:", s_); ok = False
    internal = [e for e in edges if e["resolved"] in ("yes", "no")]
    rate = sum(e["resolved"] == "no" for e in internal) / len(internal)
    if rate >= 0.10:
        print(f"FAIL: unresolved rate {rate:.0%}"); ok = False
    # the finder can fail: made-up chunk, made-up index
    chunk = {"chunk_id": "p:wording:9.1", "policy_id": "p", "title": "Made up", "text": "As per Clause 3.4 and Section 2 and Excl07; see Section 12 of the Insurance Act; Annexure\nIII."}
    fake = [{"chunk_id": f"p:wording:{i}", "policy_id": "p", "title": "t", "section_path": ["x"], "text": "t"} for i in ("3.4", "2", "9.1", "x.Excl07", "Annexure III")]
    got = {(e["matched_text"], e["resolved"]) for e in X.find_refs("9.1", chunk, X.Index(fake))}
    want = {("Clause 3.4", "yes"), ("Section 2", "yes"), ("Excl07", "yes"), ("Section 12", "external"), ("Annexure III", "yes")}
    if got != want:
        print("FAIL: finder on made-up text:", got ^ want); ok = False
    if ok:
        print(f"[ok] {len(edges)} edges: targets exist in the same policy, 3 known cases present, unresolved rate {rate:.0%} "
              f"({sum(e['resolved'] == 'no' for e in internal)} of {len(internal)} internal), finder passes on made-up text")
    return ok


if __name__ == "__main__":
    sys.exit(0 if run_checks() else 1)
