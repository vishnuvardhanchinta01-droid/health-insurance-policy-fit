#!/usr/bin/env python3
"""Phase 1, step 6: regression tests for the section-tree detector.

Two checks:
1. No duplicate chunk_id across a policy's wording tree. The chunk_id format
   (policy_id:doc_type:clause_id:p<start>) includes the page a clause starts
   on specifically because clause numbering can legitimately repeat with no
   group marker to scope it (Tata restarts flat numbering more than once
   within the same top-level section) -- the page is what disambiguates it,
   so this test also catches a regression if that page suffix ever gets
   dropped from the id.
2. Golden-file comparison: each policy's printed tree is compared byte-for-byte
   against tests/phase1/golden/<policy>_section_tree.txt. A confirmed, reviewed
   tree should not silently change -- if insurer documents, extraction, or the
   detector logic change, this test fails and the diff has to be reviewed
   before the golden file is deliberately regenerated (not auto-updated).

Run from the project folder:  python tests/phase1/test_section_tree.py
Regenerate golden files (only after reviewing the new tree by hand):
  python tests/phase1/test_section_tree.py --update-golden
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "phase1"))

from chunk_config import CONFIG
from chunk_section_tree import build_policy_tree, render
from chunk_quality import assign_chunk_ids

GOLDEN_DIR = Path(__file__).resolve().parent / "golden"


def run(update_golden=False):
    failures = []
    for pid, cfg in CONFIG.items():
        pt = build_policy_tree(pid, cfg)
        top_walk, tree = pt.top_walk, pt.tree
        rendered = render(pid, pt.pattern, top_walk, tree)

        chunk_ids = assign_chunk_ids(pid, top_walk, tree)
        dupes = {c for c in chunk_ids if chunk_ids.count(c) > 1}
        if dupes:
            failures.append(f"{pid}: duplicate chunk_ids: {sorted(dupes)}")
        else:
            print(f"[ok] {pid}: {len(chunk_ids)} chunk_ids, no duplicates")

        golden_path = GOLDEN_DIR / f"{pid}_section_tree.txt"
        if update_golden:
            golden_path.write_text(rendered + "\n")
            print(f"[updated golden] {golden_path.relative_to(ROOT)}")
            continue

        if not golden_path.exists():
            failures.append(f"{pid}: no golden file at {golden_path.relative_to(ROOT)} -- "
                             f"run with --update-golden after reviewing the tree")
            continue

        expected = golden_path.read_text().rstrip("\n")
        actual = rendered.rstrip("\n")
        if expected != actual:
            failures.append(f"{pid}: section tree does not match golden file "
                             f"{golden_path.relative_to(ROOT)} -- review the diff before updating it")
        else:
            print(f"[ok] {pid}: matches golden file")

    if failures:
        print("\nFAILURES:")
        for f in failures:
            print(f"  - {f}")
        return False
    return True


if __name__ == "__main__":
    update = "--update-golden" in sys.argv
    ok = run(update_golden=update)
    sys.exit(0 if ok else 1)
