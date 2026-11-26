#!/usr/bin/env python3
"""Phase 1, step 6: clause-level numbering inside Definitions.

Each group of definitions (Care 2.1.x, ReAssure 3.1.x, Tata 1.i.x ...) must run 1..N with no missing,
out-of-order or duplicated number, unless the insurer's config declares it in known_clause_gaps with a
written reason. A declaration that is no longer a real gap is also a failure (stale).
Prints the per-document list of gaps either way.

Run from the project folder:  python tests/phase1/test_clause_numbering.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "phase1"))

from chunk_config import CONFIG
from chunk_section_tree import build_policy_tree
from chunk_guard import clause_gap_report, clause_gap_issues
from chunk_titles import DEF_SECTION_RE


def fake(ids):
    return [{"id": f"1.{i}", "title": "x", "children": []} for i in ids]


def test_checker_can_fail():
    ok = True
    top = [{"number": 1, "title": "Definitions"}]
    cases = [("1..5 passes", [1, 2, 3, 4, 5], {}, False),
             ("missing 3 fails", [1, 2, 4, 5], {}, True),
             ("declared missing passes", [1, 2, 4, 5], {"1": {3: "absent from the source document"}}, False),
             ("out of order fails", [1, 3, 2, 4], {}, True),
             ("duplicate fails", [1, 2, 2, 3], {}, True),
             ("stale declaration fails", [1, 2, 3], {"1": {3: "this number is actually present"}}, True),
             ("declaration without reason fails", [1, 2, 4], {"1": {3: ""}}, True)]
    for name, ids, known, should_fail in cases:
        rep = clause_gap_report(top, {1: fake(ids)}, DEF_SECTION_RE)
        if bool(clause_gap_issues(rep, known)) != should_fail:
            print(f"FAIL checker: {name}"); ok = False
    if ok:
        print(f"[ok] clause checker behaves on {len(cases)} synthetic cases")
    return ok


def test_real_documents():
    ok = True
    for pid, cfg in CONFIG.items():
        pt = build_policy_tree(pid, cfg)
        rep = clause_gap_report(pt.top_walk, pt.tree, DEF_SECTION_RE)
        issues = clause_gap_issues(rep, cfg.get("known_clause_gaps", {}))
        for parent, r in rep.items():
            gaps = f"missing {r['missing']}" if r["missing"] else ""
            gaps += f" out-of-order {r['misplaced']}" if r["misplaced"] else ""
            gaps += f" duplicate {r['duplicate']}" if r["duplicate"] else ""
            print(f"      {pid:20} {parent:5} {r['count']:3} clauses, 1..{r['max']:<3} {gaps.strip() or 'no gaps'}")
        if issues:
            ok = False
            print(f"FAIL {pid}: {issues}")
        else:
            print(f"[ok] {pid}: all gaps declared with a reason, none stale")
    return ok


if __name__ == "__main__":
    results = [test_checker_can_fail(), test_real_documents()]
    sys.exit(0 if all(results) else 1)
