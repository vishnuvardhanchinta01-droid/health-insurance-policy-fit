#!/usr/bin/env python3
"""Phase 1, step 6: quality-gate tests for the chunk-building logic.

1. No chunk above the garble threshold is left unflagged -- if garble_score()
   or GARBLE_THRESHOLD change and a bad chunk stops getting flagged, this
   fails loudly instead of silently shipping corrupted text.
2. chunk_ids are stable under a change of extractor. Built as a targeted
   check on Niva ReAssure specifically, since it's the one document where
   both pypdf and pdfplumber produce genuinely clean, comparable text (see
   docs/parse_comparison.md) -- comparing ids against a known-garbled
   extraction (e.g. pdfplumber on Care Classic or Tata) wouldn't be a
   meaningful test of id stability, just a test of garbling.

Run from the project folder:  python tests/phase1/test_chunk_quality.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "phase1"))

from chunk_config import CONFIG
from chunk_section_tree import build_policy_tree, build_subtree, pick_best_top_walk, BoldChecker
from chunk_quality import walk_all, garble_score, tag_garble, assign_chunk_ids, GARBLE_THRESHOLD

import json


def test_no_unflagged_garbled_chunk():
    failures = []
    for pid, cfg in CONFIG.items():
        pt = build_policy_tree(pid, cfg)
        nodes = walk_all(pt.top_walk, pt.tree)
        tag_garble(nodes)
        for n in nodes:
            text = " ".join(n.get("body_lines", []))
            if text.strip() and garble_score(text) >= GARBLE_THRESHOLD and n.get("text_quality") != "suspect":
                failures.append(f"{pid}:{n.get('id', n.get('number'))} scores above threshold but isn't flagged")
    if failures:
        print("FAIL: test_no_unflagged_garbled_chunk")
        for f in failures:
            print(f"  - {f}")
        return False
    print("[ok] test_no_unflagged_garbled_chunk")
    return True


def _build_with_extractor(pid, cfg, rows):
    bold = BoldChecker(cfg["wording_pdf"])
    try:
        corrections = cfg.get("heading_corrections", ())
        pattern, top_walk = pick_best_top_walk(rows, cfg["top_patterns"], cfg["known_gaps"],
                                                bold, corrections)
        tree, _, _ = build_subtree(rows, cfg, top_walk)
    finally:
        bold.close()
    return set(assign_chunk_ids(pid, top_walk, tree))


def test_chunk_ids_stable_across_extractor():
    """Run on all four wordings, not just the one document known to be clean
    under both extractors -- reports which ones actually differ, rather than
    assuming only the documented Aspire/Tata/Care extraction quirks matter.
    A document whose non-default extractor is known to garble text (see
    docs/parse_comparison.md) is EXPECTED to differ -- this is reported as a
    known mismatch, not a silent pass or an unexplained failure."""
    import pdfplumber

    expected_to_differ = {"tata_medicare_plus", "care_classic"}  # pdfplumber garbles these (see parse_comparison.md)
    results = {}
    for pid, cfg in CONFIG.items():
        rows_pypdf = [json.loads(l) for l in open(cfg["stripped_jsonl"])]
        ids_pypdf = _build_with_extractor(pid, cfg, rows_pypdf)

        with pdfplumber.open(str(cfg["wording_pdf"])) as pdf:
            rows_plumber = [{"page": i + 1, "text": p.extract_text() or ""} for i, p in enumerate(pdf.pages)]
        ids_plumber = _build_with_extractor(pid, cfg, rows_plumber)

        results[pid] = (ids_pypdf, ids_plumber)

    ok = True
    for pid, (ids_a, ids_b) in results.items():
        only_a, only_b = ids_a - ids_b, ids_b - ids_a
        differs = bool(only_a or only_b)
        if differs and pid not in expected_to_differ:
            ok = False
            print(f"FAIL (unexpected): {pid} chunk_ids differ between extractors "
                  f"-- only pypdf: {len(only_a)}, only pdfplumber: {len(only_b)}")
        elif differs:
            print(f"[expected mismatch] {pid}: differs between extractors "
                  f"(only pypdf: {len(only_a)}, only pdfplumber: {len(only_b)}) -- "
                  f"{pid} is a documented case where the non-default extractor garbles text")
        else:
            print(f"[ok] {pid}: {len(ids_a)} chunk_ids identical under both extractors")
    return ok


if __name__ == "__main__":
    ok = test_no_unflagged_garbled_chunk()
    ok = test_chunk_ids_stable_across_extractor() and ok
    sys.exit(0 if ok else 1)
