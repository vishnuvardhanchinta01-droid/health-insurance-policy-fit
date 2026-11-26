#!/usr/bin/env python3
"""Phase 1, step 6: extractor pin (manifest.csv) and the structural fallback guard.

1. Every wording and CIS document of the four policies has a pin, and the wording pins
   match rules v1 in docs/parse_comparison.md (pdfplumber only for niva_aspire).
2. With the correct pins the guard finds nothing, so no fallback happens.
3. The guard CAN fire: give Tata and Care the garbled pdfplumber text as if it were the
   pinned extractor's output. The guard must object, switch to pypdf, set fallback=True,
   and the tree it keeps must be clean.

Run from the project folder:  python tests/phase1/test_extractor_guard.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "phase1"))

from chunk_config import CONFIG
from chunk_guard import resolve_policy_tree, rows_from_other_extractor
from extractors import pinned_extractor

RULES_V1 = {"tata_medicare_plus": "pypdf", "care_classic": "pypdf",
            "niva_reassure": "pypdf", "niva_aspire": "pdfplumber"}


def test_pins():
    ok = True
    for pid, want in RULES_V1.items():
        got = pinned_extractor(pid, "wording")
        cis = pinned_extractor(pid, "cis")
        if got != want or cis != "pypdf":
            print(f"FAIL {pid}: wording pin {got!r} (want {want!r}), cis pin {cis!r}"); ok = False
    if ok:
        print("[ok] all 8 documents pinned in manifest.csv; wording pins match rules v1")
    return ok


def test_correct_pins_need_no_fallback():
    ok = True
    for pid in CONFIG:
        res = resolve_policy_tree(pid)
        if res.fallback or res.pinned_issues:
            print(f"FAIL {pid}: guard objected to the pinned extractor: {res.pinned_issues}"); ok = False
        else:
            print(f"[ok] {pid}: pinned {res.extractor}, guard clean, no fallback")
    return ok


def test_guard_fires_on_bad_pin():
    ok = True
    # Tata is not tested here: its wording is OCR'd (every page re-read from the rendered image), so it no
    # longer depends on the extractor at all; see test_tata_wording_is_extractor_independent.
    for pid in ("care_classic",):
        cfg = CONFIG[pid]
        bad_rows = rows_from_other_extractor(pid, cfg, "pdfplumber")  # known to garble this one
        res = resolve_policy_tree(pid, pinned_rows=bad_rows, pinned="pdfplumber")
        if not (res.fallback and res.extractor == "pypdf" and res.pinned_issues and not res.used_issues):
            print(f"FAIL {pid}: fallback={res.fallback} extractor={res.extractor} "
                  f"pinned_issues={len(res.pinned_issues)} used_issues={res.used_issues}"); ok = False
        else:
            print(f"[ok] {pid}: bad pin (pdfplumber) caught -> {res.pinned_issues[0][:70]}... "
                  f"-> fell back to {res.extractor}, fallback flag set, kept tree is clean")
    return ok


def test_tata_wording_is_extractor_independent():
    """Every Tata wording page is OCR output, re-read with tesseract from the rendered page, so the text is
    identical whichever extractor is pinned (the extractor only matters for native pages)."""
    cfg = CONFIG["tata_medicare_plus"]
    a = rows_from_other_extractor("tata_medicare_plus", cfg, "pdfplumber")
    b = rows_from_other_extractor("tata_medicare_plus", cfg, "pypdf")
    ok = a == b
    print("[ok] Tata wording text is identical under pypdf and pdfplumber (all pages OCR)" if ok
          else "FAIL: Tata wording differs between extractors")
    return ok


if __name__ == "__main__":
    results = [test_pins(), test_correct_pins_need_no_fallback(), test_guard_fires_on_bad_pin(),
               test_tata_wording_is_extractor_independent()]
    sys.exit(0 if all(results) else 1)
