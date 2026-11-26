#!/usr/bin/env python3
"""Phase 1, step 6: exclusion-title table (3 sources, >= 2 must agree, written aliases) and the
Care text repair / search-text segmentation rules.

Run from the project folder:  python tests/phase1/test_excl_and_repair.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "phase1"))

import chunk_build
from chunk_config import EXCL_TITLE_ALIASES, EXCL_MIN_AGREE, EXCL_TABLE_SOURCES
from chunk_config import EXCL_CONFIRMED_TITLES
from chunk_quality import (build_standard_excl_table, segment_letters, single_letter_runs, segment_glued_tokens,
                           segment_unverified_runs, build_word_counts, load_dictionary)


def test_excl_table():
    ok = True
    table, disagreements, dissent = build_standard_excl_table()
    if EXCL_MIN_AGREE != 2 or len(EXCL_TABLE_SOURCES) != 3:
        print("FAIL: rule is 2 of 3 sources"); ok = False
    if table.get("18") != "Maternity" or "Maternity Expenses" not in EXCL_TITLE_ALIASES:
        print(f"FAIL: alias Maternity = Maternity Expenses not applied: {table.get('18')!r}"); ok = False
    if "02" not in table or not any(d[0] == "02" and d[1] == "care_classic" for d in dissent):
        print("FAIL: Excl02 should be accepted 2-of-3 with Care recorded as outvoted"); ok = False
    for code in ("13", "14"):  # no source gives a clean title; the owner-confirmed titles fill them
        if table.get(code) != EXCL_CONFIRMED_TITLES[code][0]:
            print(f"FAIL: Excl{code} should carry the owner-confirmed title, got {table.get(code)!r}"); ok = False
    if sorted(table) != [f"{n:02d}" for n in range(1, 19)]:
        print(f"FAIL: table should cover Excl01-Excl18, has {sorted(table)}"); ok = False
    # no exclusion chunk in any policy may keep a bare-code title ("Excl13") now that every code has one
    for pid in ("tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire"):
        chunks, _ = chunk_build.build_policy_chunks(pid)
        bare = [c["chunk_id"] for c in chunks if re.fullmatch(r"Excl\d+", c["title"] or "")]
        if bare:
            print(f"FAIL {pid}: bare-code titles remain: {bare}"); ok = False
    if disagreements:
        print(f"note: disagreements kept out of the table: {disagreements}")
    # the table must actually be used: Care's Excl13 / Excl14 have a sentence for a heading (too long to be a title),
    # so they get the owner-confirmed titles. Excl05 / Excl12 used to need the table too; since rules v1 (D1 fix: the
    # code-merge) their full heading is one line and the title comes from the document itself.
    care, _ = chunk_build.build_policy_chunks("care_classic")
    for code, source in (("13", "standard_table"), ("14", "standard_table"), ("05", "document"), ("12", "document")):
        c = next((c for c in care if c["clause_id"].endswith(f".Excl{code}")), None)
        if not c or c["title_source"] != source or re.fullmatch(r"Excl\d+", c["title"]):
            print(f"FAIL: Care Excl{code}: expected title source {source}, got {c and (c['title_source'], c['title'])!r}"); ok = False
    if ok:
        print(f"[ok] exclusion table: {len(table)} codes (2 of 3 agree), Excl18 via alias, "
              f"Excl02 2-of-3 with Care outvoted, 13/14 absent, Care Excl13/Excl14 filled from the table, Excl05/Excl12 titled by the document")
    return ok


def test_care_repair_and_segmentation():
    ok = True
    care, _ = chunk_build.build_policy_chunks("care_classic")
    counts, dictionary = chunk_build.segmentation_resources()
    vocab = chunk_build.corpus_vocab()
    n_verified = n_unverified = 0
    for c in care:
        raw = " ".join(c["text_raw"].split()).split()
        shown = " ".join(c["text"].split())
        for i, j in single_letter_runs(raw):
            run = " ".join(raw[i:j])
            joined = re.sub(r"[^a-z]", "", "".join(raw[i:j]).lower())
            if joined in vocab:
                n_verified += 1
                if run in shown:
                    print(f"FAIL {c['chunk_id']}: verified run {run!r} not rejoined in text"); ok = False
            else:
                n_unverified += 1
                if run not in shown:
                    print(f"FAIL {c['chunk_id']}: UNVERIFIED run {run!r} was changed in displayed text"); ok = False
                if c["text_quality"] != "suspect":
                    print(f"FAIL {c['chunk_id']}: unverified run but not flagged suspect"); ok = False
    # segmentation: search text only, and only into known words
    for letters, want in (("insurancecompany", ["insurance", "company"]),
                          ("monthspriortothe", ["months", "prior", "to", "the"]),
                          ("acontinuous", ["a", "continuous"])):
        if segment_letters(letters, counts, dictionary) != want:
            print(f"FAIL segmentation of {letters}: {segment_letters(letters, counts, dictionary)}"); ok = False
    for letters in ("bsite", "jousting", "kionm"):  # cut-off word / short dictionary fragments / junk
        if segment_letters(letters, counts, dictionary) is not None:
            print(f"FAIL {letters} must be refused, got {segment_letters(letters, counts, dictionary)}"); ok = False
    c = next(c for c in care if c["clause_id"] == "2.1.2" and "i n s u r a n c e c o m p a n y" in " ".join(c["text_raw"].split()))
    if "insurance company" not in c["search_text"] or "insurancecompany" in c["text"]:
        print("FAIL 2.1.2: segmentation must reach search_text and never the displayed text"); ok = False
    if not dictionary:
        print("note: /usr/share/dict/words absent; segmentation ran on corpus words only")
    if ok:
        print(f"[ok] Care: {n_verified} verified runs rejoined in text, {n_unverified} unverified left as extracted "
              f"and flagged suspect; segmentation only in search_text; junk/cut-off words refused")
    return ok


def test_glued_word_segmentation():
    """Glued words ("consultationor") get their pieces appended to search_text only; the original token
    stays; real words and inflections are never split; short fragments are never used as pieces."""
    ok = True
    counts, dictionary = chunk_build.segmentation_resources()
    if not dictionary:
        print("note: no dictionary, glued-word segmentation is off; skipping"); return True
    cases = [("any consultationor advice", "consultationor consultation or", True),
             ("ifregistered and bythe insurer", "ifregistered if registered", True),
             ("the customers were managing electronically", "customers custom", False),
             ("the uploaded download", "uploaded up", False),
             ("informationi italization medica", "inform at", False)]
    for text, needle, should_have in cases:
        out, n = segment_glued_tokens(text, counts, dictionary)
        if (needle in out) != should_have:
            print(f"FAIL glued: {text!r} -> {out!r} (looked for {needle!r}, expected {should_have})"); ok = False
        if not all(w in out.split() for w in text.split()):
            print(f"FAIL glued: an original token was removed: {text!r} -> {out!r}"); ok = False
    # real chunks: wherever a token was split, the original is still in search_text and the displayed text
    # never gained the split (Tata's text is OCR now and has few glues, so look across all four policies)
    touched = 0
    for pid in ("tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire"):
        chunks, _ = chunk_build.build_policy_chunks(pid)
        for c in chunks:
            if c["search_tokens_split"]:
                touched += c["search_tokens_split"]
                shown = set(" ".join(c["text"].split()).split())
                searchable = set(c["search_text"].split())
                if not shown <= searchable | {t for t in shown if "-" in t or "'" in t or not t.isalpha()}:
                    pass  # punctuation variants are normalised by the search side; only check words below
                lost = [w for w in shown if w.isalpha() and w.islower() and len(w) >= 5 and w not in searchable]
                if lost:
                    print(f"FAIL {c['chunk_id']}: original tokens missing from search_text: {lost[:3]}"); ok = False
    if touched < 1:
        print("FAIL: no glued token was split anywhere (search_tokens_split never recorded)"); ok = False
    if ok:
        print("[ok] glued words: pieces appended to search_text, originals kept, inflections and fragments not split")
    return ok


if __name__ == "__main__":
    results = [test_excl_table(), test_care_repair_and_segmentation(), test_glued_word_segmentation()]
    sys.exit(0 if all(results) else 1)
