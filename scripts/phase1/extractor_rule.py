#!/usr/bin/env python3
"""Phase 1, step 6: the extractor rule as a runnable, reproducible script.

For each wording PDF and each extractor (pypdf, pdfplumber):
  1. STRUCTURAL VETO: strip the pages the way strip_headers.py does, build the section tree and run
     the structural guard (chunk_guard.structural_issues). An extractor that fails is not eligible.
     This is what rules out pdfplumber on Tata and Care (columns interleave, headings are lost).
  2. Among eligible extractors, the lowest FRAGMENT RATE wins: 1-2 letter tokens that are not real
     words ("Pr eamble", "Da y"), per 1000 characters of raw text.
Prints the scores, the winner, and whether it equals the pin in manifest.csv.

The earlier "split-word rate" in docs/parse_comparison.md could not be reproduced (its code is not in
the repository); this script replaces it with something anyone can rerun.

Run:  .venv/bin/python scripts/phase1/extractor_rule.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from chunk_config import CONFIG
from chunk_guard import _tree_and_issues
from chunk_quality import is_fragment
from extractors import pinned_extractor
from strip_headers import extract_pages, strip_pages, SCOPE


# Owner decisions to keep a pin that the rule does not pick. The rule is advice, the pin is the decision.
ACCEPTED_DIFFERENCES = {
    "niva_reassure": "owner decision 2026-11-15: keep pypdf; the rule prefers pdfplumber (fewer stray "
                     "fragments) but both extractors give identical trees and chunk ids",
}


def fragment_rate(pages):
    toks = [t for p in pages for t in p.split()]
    frags = sum(1 for t in toks if is_fragment(t))
    chars = sum(len(p) for p in pages)
    return frags, 1000 * frags / chars


def score_document(pid):
    cfg = CONFIG[pid]
    out = {}
    for ex in ("pypdf", "pdfplumber"):
        pages = extract_pages(cfg["wording_pdf"], ex, pid, "wording")
        rows = strip_pages(pages, pid, "wording", SCOPE[pid]["uin"])[0]
        _, issues = _tree_and_issues(pid, cfg, rows)
        out[ex] = {"frags": fragment_rate(pages), "issues": issues}
    eligible = [e for e in out if not out[e]["issues"]]
    winner = min(eligible, key=lambda e: out[e]["frags"][1]) if eligible else None
    return out, winner


def main():
    print(f"{'policy':20} {'extractor':11} {'fragments':>9} {'per 1k':>7}  guard")
    verdicts = []
    for pid in CONFIG:
        scores, winner = score_document(pid)
        for ex, s in scores.items():
            guard = "clean" if not s["issues"] else "VETO: " + s["issues"][0][:60]
            print(f"{pid:20} {ex:11} {s['frags'][0]:9} {s['frags'][1]:7.2f}  {guard}")
        pin = pinned_extractor(pid, "wording")
        verdicts.append((pid, winner, pin))
    print()
    for pid, winner, pin in verdicts:
        verdict = "MATCH" if winner == pin else (
            f"DIFFERS (accepted: {ACCEPTED_DIFFERENCES[pid]})" if pid in ACCEPTED_DIFFERENCES else "DIFFERS")
        print(f"{pid:20} rule picks {winner or 'NONE':10} pin is {pin:10} {verdict}")


if __name__ == "__main__":
    main()
