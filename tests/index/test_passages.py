#!/usr/bin/env python3
"""B2 tests: item-level passages (data/parsed/passages.jsonl).

  1. every passage has exactly one parent, and the parent exists in the SAME policy's chunk file
  2. every chunk has at least one passage; passage ids are unique
  3. each parent's words are covered >= 99% by its passages' item texts (nothing is lost by splitting)
  4. a chunk is split only into 4 or more item passages; every other chunk is exactly one "whole" passage with its own text
  5. the Care exclusion item 16 (TV charge, inside a list that also holds the nuclear exclusion) is its own passage
  6. chunks declared as truncated at the source carry text_quality "truncated_source" (and no other passage does)
  7. the conjunctive obesity list (Aspire Excl06) and the hospital criteria (Care 2.1.18) are NOT split

Run from the project folder:  .venv/bin/python tests/index/test_passages.py
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tests" / "phase1"))
sys.path.insert(0, str(ROOT / "scripts" / "index"))
from test_excl_items import KNOWN_SOURCE_TRUNCATION  # noqa: E402
import passages as P  # noqa: E402


def words(t):
    return re.findall(r"[a-z0-9]+", t.lower())


def run_checks():
    chunks = {}
    for pol in P.POLICIES:
        for line in open(ROOT / "data" / "parsed" / "chunks" / f"{pol}.jsonl"):
            c = json.loads(line)
            chunks[c["chunk_id"]] = c
    ps = [json.loads(l) for l in open(ROOT / "data" / "parsed" / "passages.jsonl")]
    ok = True
    ids = Counter(p["passage_id"] for p in ps)
    dup = [i for i, n in ids.items() if n > 1]
    if dup:
        print("FAIL: duplicate passage ids", dup[:5]); ok = False
    bad = [p["passage_id"] for p in ps if not isinstance(p["parent_chunk_id"], str) or p["parent_chunk_id"] not in chunks
           or chunks[p["parent_chunk_id"]]["policy_id"] != p["policy_id"]]
    if bad:
        print("FAIL: passages without exactly one valid parent in the same policy:", bad[:5]); ok = False
    by_parent = defaultdict(list)
    for p in ps:
        by_parent[p["parent_chunk_id"]].append(p)
    missing = sorted(set(chunks) - set(by_parent))
    if missing:
        print("FAIL: chunks without a passage:", missing[:5]); ok = False
    worst = (1.0, "")
    for cid, plist in by_parent.items():
        have = Counter(w for p in plist for w in words(p["item_text"]))
        need = Counter(words(chunks[cid]["text"]))
        cov = sum(min(n, have[w]) for w, n in need.items()) / max(1, sum(need.values()))
        worst = min(worst, (cov, cid))
        if cov < 0.99:
            print(f"FAIL: {cid} covered only {cov:.3f} by its passages"); ok = False
    for cid, plist in by_parent.items():
        kinds = Counter(p["passage_kind"] for p in plist)
        if kinds["whole"]:
            if len(plist) != 1 or plist[0]["text"] != chunks[cid]["text"]:
                print(f"FAIL: {cid} is a pass-through chunk but is not exactly one passage with its own text"); ok = False
        elif kinds["item"] < 4 or kinds["intro"] > 1:
            print(f"FAIL: {cid} split into {kinds['item']} items and {kinds['intro']} intro passages"); ok = False
    tv = [p for p in ps if p["parent_chunk_id"] == "care_classic:wording:4.2~3" and "T.V." in p["item_text"]]
    if len(tv) != 1 or not tv[0]["item_text"].lstrip().startswith("16.") or "uclear" in tv[0]["item_text"]:
        print("FAIL: Care TV charge (item 16) is not its own passage:", [p["passage_id"] for p in tv]); ok = False
    trunc = {p["parent_chunk_id"] for p in ps if p["text_quality"] == "truncated_source"}
    if trunc != set(KNOWN_SOURCE_TRUNCATION):
        print("FAIL: truncated_source passages", sorted(trunc), "!= declared", sorted(KNOWN_SOURCE_TRUNCATION)); ok = False
    for cid in ("niva_aspire:wording:5.Excl06", "care_classic:wording:2.1.18"):
        if any(p["passage_kind"] != "whole" for p in by_parent[cid]):
            print(f"FAIL: {cid} is a conjunctive list and must stay one passage"); ok = False
    if ok:
        n_split = sum(1 for pl in by_parent.values() if pl[0]["passage_kind"] != "whole")
        print(f"[ok] {len(ps)} passages from {len(chunks)} chunks ({n_split} split); one valid parent each; worst parent coverage "
              f"{worst[0]:.3f}; TV charge is its own passage; truncated_source = the {len(trunc)} declared chunks; "
              f"conjunctive lists stay whole")
    return ok


if __name__ == "__main__":
    sys.exit(0 if run_checks() else 1)
