#!/usr/bin/env python3
"""Phase 1, step 6: top-level numbering must be contiguous unless the insurer's config
declares the gap with a reason (known_gaps = {number: "reason"}).

Two parts: (a) the checker itself is tested on made-up walks so we know it CAN fail,
(b) the real four documents are checked.

Run from the project folder:  python tests/phase1/test_numbering.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "phase1"))

from chunk_config import CONFIG
from chunk_section_tree import build_policy_tree, BoldChecker
from chunk_guard import numbering_issues, walk_stopped_early


def walk(*nums):
    return [{"number": n} for n in nums]


def test_checker_can_fail():
    ok = True
    cases = [
        ("contiguous passes", walk(1, 2, 3), {}, False),
        ("missing section 3 fails", walk(1, 2, 4), {}, True),
        ("declared gap with reason passes", walk(1, 2, 4), {3: "section 3 is absent in the source PDF"}, False),
        ("declared gap without reason fails", walk(1, 2, 4), {3: ""}, True),
        ("annexures I..III pass", walk(1, "Annexure I", "Annexure II", "Annexure III"), {}, False),
        ("annexure II missing fails", walk(1, "Annexure I", "Annexure III"), {}, True),
        ("annexure A passes", walk(1, "Annexure A"), {}, False),
    ]
    for name, w, gaps, should_fail in cases:
        failed = bool(numbering_issues(w, gaps))
        if failed != should_fail:
            print(f"FAIL checker: {name}"); ok = False
    if ok:
        print(f"[ok] checker behaves on {len(cases)} synthetic walks (it can fail, and declared gaps work)")
    return ok


def test_real_documents():
    ok = True
    for pid, cfg in CONFIG.items():
        pt = build_policy_tree(pid, cfg)
        issues = numbering_issues(pt.top_walk, cfg.get("known_gaps", {}))
        rows = [json.loads(l) for l in open(cfg["stripped_jsonl"])]
        bold = BoldChecker(cfg["wording_pdf"])
        try:
            early = walk_stopped_early(rows, pt.top_walk, pt.pattern, bold.is_bold, cfg.get("skip_pages", {}))
        finally:
            bold.close()
        nums = [n["number"] for n in pt.top_walk]
        if issues or early:
            ok = False
            print(f"FAIL {pid}: {issues} {('walk may have stopped early at ' + str(early[:2])) if early else ''}")
        else:
            print(f"[ok] {pid}: {nums} contiguous, declared gaps: {cfg.get('known_gaps') or 'none'}")
    return ok


if __name__ == "__main__":
    results = [test_checker_can_fail(), test_real_documents()]
    sys.exit(0 if all(results) else 1)
