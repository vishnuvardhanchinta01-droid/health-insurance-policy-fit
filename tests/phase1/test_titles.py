#!/usr/bin/env python3
"""Phase 1, step 6: title clean-up (chunk_titles.py).

Known cases that must hold, plus structural rules:
  * wrapped headings are joined (Tata section 5 "... Claims Payment"),
  * a definition clause's title is the defined term and the full sentence stays in the text,
  * no title in a definitions section is a long sentence,
  * no title is a duplicate of itself ("X X"),
  * an undetected term gives an empty title, never a sentence fragment.

Run from the project folder:  python tests/phase1/test_titles.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "phase1"))

import chunk_build
from chunk_config import CONFIG
from chunk_quality import walk_all
from chunk_titles import DEF_SECTION_RE


def test_known_cases():
    ok = True
    tata, trep = chunk_build.build_policy_chunks("tata_medicare_plus")
    sec5 = next(n for n in trep["top_walk"] if n["number"] == 5)
    if sec5["title"] != "Claims Procedure and Claims Payment":
        print(f"FAIL Tata section 5 title: {sec5['title']!r}"); ok = False
    rea, _ = chunk_build.build_policy_chunks("niva_reassure")
    c = next(c for c in rea if c["clause_id"] == "3.1.23")
    if c["title"] != "Inpatient Care" or not c["text"].startswith("Inpatient Care means") \
            or c["title_source"] != "defined_term":
        print(f"FAIL ReAssure 3.1.23: title={c['title']!r} text starts {c['text'][:30]!r}"); ok = False
    if ok:
        print("[ok] Tata section 5 joined; ReAssure 3.1.23 titled 'Inpatient Care' with its full sentence in the text")
    return ok


def test_structural_rules():
    ok = True
    for pid in CONFIG:
        _, rep = chunk_build.build_policy_chunks(pid)
        for sec in rep["top_walk"]:
            defs = bool(DEF_SECTION_RE.search(sec["title"]))
            for n in walk_all([sec], rep["tree"]):
                t = n["title"]
                words = t.split()
                if defs and n is not sec and len(words) > 8:
                    print(f"FAIL {pid} {n.get('id')}: long title in definitions: {t[:60]!r}"); ok = False
                if len(words) >= 2 and len(words) % 2 == 0 and words[:len(words) // 2] == words[len(words) // 2:]:
                    print(f"FAIL {pid} {n.get('id')}: duplicated title {t!r}"); ok = False
                if n.get("title_quality") == "none" and t != "":
                    print(f"FAIL {pid} {n.get('id')}: title_quality none but title {t!r}"); ok = False
    if ok:
        print("[ok] no long titles in definitions sections, no duplicated titles, empty title only when undetected")
    return ok


def test_heading_length_guard():
    """No heading over 20 words and none containing 'means', in all four documents; and the rule that
    produces this behaves: long list-item sentences and "Label: long sentence" headings are trimmed, short
    real headings are left alone (Care "Optional Benefit : Room Rent and ICU Modification")."""
    from chunk_titles import heading_label, MAX_TITLE_WORDS, MEANS_RE
    ok = True
    cases = [("Lock the Clock: Your age is locked at entry when you buy the policy, till a claim is paid.",
              ("Lock the Clock", "label_before_colon")),
             ("Online sessions on Emotional Wellness. Can be availed only through our Partner network.",
              ("Online sessions on Emotional Wellness", "first_sentence")),
             ("Treatment related to intentional self inflicted Injury or attempted suicide by any means.",
              ("", "undetected")),
             ("Optional Benefit : Room Rent and ICU Modification", None),
             ("Claim process for Section 4.16 (Second Medical Opinion), if availed on Cashless Facility:", None),
             ("General Terms and Clauses", None)]
    for title, want in cases:
        got = heading_label(title)
        if got != want:
            print(f"FAIL heading_label({title[:50]!r}) = {got}, expected {want}"); ok = False
    for pid in CONFIG:
        _, rep = chunk_build.build_policy_chunks(pid)
        for n in walk_all(rep["top_walk"], rep["tree"]):
            t = n["title"]
            if len(t.split()) > MAX_TITLE_WORDS or MEANS_RE.search(t):
                print(f"FAIL {pid} {n.get('id') or n['number']}: heading carries body text: {t[:60]!r}"); ok = False
    if ok:
        print("[ok] heading-length guard: no title over 20 words or containing 'means' in any document; trimming rule behaves")
    return ok


if __name__ == "__main__":
    results = [test_known_cases(), test_structural_rules(), test_heading_length_guard()]
    sys.exit(0 if all(results) else 1)
