#!/usr/bin/env python3
"""Phase 1, step 6: tests for the chunk builder (scripts/phase1/chunk_build.py).

1. Determinism: two separate processes with different PYTHONHASHSEED values write
   byte-identical files, and they equal what the in-process builder produces.
2. Coverage: counted from the stripped pages, not from the tree. The identity
   live = headings + chunked + uncovered must hold (no line goes missing), and no line
   may be uncovered unless a per-insurer rule declares it (skip_pages / skip_lines,
   each with a reason). Skipped-by-rule and uncovered are reported separately.
3. Every Preamble, annexure and top-level section ends up with chunks (a section with
   no text of its own must have children that do).
4. Chunk invariants: all labels present, no empty text, <= 300 words, chunk_ids unique,
   page numbers inside the document, parent_chunk_id set exactly when a node was split.

Run from the project folder:  python tests/phase1/test_chunk_build.py
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "phase1"))

from chunk_config import CONFIG
import chunk_build
from chunk_build import serialize, MAX_WORDS, nid

_memo = {}


def build_policy_chunks(pid):
    """Memoised: building a tree opens the PDF with pdfplumber, which is slow. The builder is
    deterministic (test_deterministic proves it), so reusing the result within one run is safe."""
    if pid not in _memo:
        _memo[pid] = chunk_build.build_policy_chunks(pid)
    return _memo[pid]


def build_cis_chunks(pid):
    return chunk_build.build_cis_chunks(pid)

REQUIRED = ["chunk_id", "policy_id", "uin", "doc_type", "section_path", "clause_id", "page_start",
            "page_end", "text", "header_text", "chunk_type", "text_raw", "text_repaired",
            "text_quality", "search_text", "title_quality", "title_source", "source_grade",
            "uin_matches_wording", "parent_chunk_id", "extractor", "extractor_fallback"]


def _run_builder(out_dir, seed):
    env = dict(os.environ, PYTHONHASHSEED=str(seed))
    subprocess.run([sys.executable, str(ROOT / "scripts" / "phase1" / "chunk_build.py"),
                    "--out", str(out_dir)], env=env, check=True, capture_output=True)


def _digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def test_deterministic():
    ok = True
    with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
        _run_builder(d1, 1)
        _run_builder(d2, 2)
        for pid in CONFIG:
            a, b = Path(d1) / f"{pid}.jsonl", Path(d2) / f"{pid}.jsonl"
            in_proc = serialize(build_policy_chunks(pid)[0]).encode("utf-8")
            if _digest(a) != _digest(b):
                print(f"FAIL {pid}: output differs between PYTHONHASHSEED=1 and =2"); ok = False
            elif a.read_bytes() != in_proc:
                print(f"FAIL {pid}: subprocess output differs from in-process output"); ok = False
            else:
                print(f"[ok] {pid}: byte-identical across seeds and processes ({_digest(a)[:12]})")
            ca, cb = Path(d1) / f"{pid}_cis.jsonl", Path(d2) / f"{pid}_cis.jsonl"
            if _digest(ca) != _digest(cb) or ca.read_bytes() != serialize(build_cis_chunks(pid)[0]).encode("utf-8"):
                print(f"FAIL {pid}: CIS output not deterministic"); ok = False
            else:
                print(f"[ok] {pid}_cis: byte-identical across seeds and processes ({_digest(ca)[:12]})")
    return ok


def test_coverage_and_top_level_chunks():
    ok = True
    for pid in CONFIG:
        chunks, rep = build_policy_chunks(pid)
        if rep["identity_gap"] != 0:
            print(f"FAIL {pid}: {rep['identity_gap']} lines unaccounted for"); ok = False
        if rep["uncovered_lines"]:
            print(f"FAIL {pid}: uncovered lines not declared by a rule: {rep['uncovered_lines'][:3]}"); ok = False
        own = rep["own_counts"]
        for sec in rep["top_walk"]:
            kids = rep["tree"][sec["number"]]

            def total(children):
                return sum(own[id(c)] + total(c["children"]) for c in children)

            subtree = own[id(sec)] + total(kids)
            if subtree == 0:
                print(f"FAIL {pid}: top-level node {nid(sec)!r} produced no chunks"); ok = False
            if isinstance(sec["number"], str) and own[id(sec)] == 0 and not kids:
                print(f"FAIL {pid}: {nid(sec)!r} (annexure/preamble) has no chunks"); ok = False
        if ok:
            print(f"[ok] {pid}: gap=0, uncovered=0, coverage {rep['coverage']:.2%} of non-header lines "
                  f"({len(rep['rule_skipped_lines'])} skipped by rule), every top-level node has chunks")
    return ok


def test_chunk_invariants():
    ok = True
    for pid, cfg in CONFIG.items():
        chunks, _ = build_policy_chunks(pid)
        n_pages = len([1 for _ in open(cfg["stripped_jsonl"])])
        ids = [c["chunk_id"] for c in chunks]
        if len(set(ids)) != len(ids):
            print(f"FAIL {pid}: duplicate chunk_ids"); ok = False
        for c in chunks:
            missing = [k for k in REQUIRED if k not in c]
            if missing:
                print(f"FAIL {c['chunk_id']}: missing {missing}"); ok = False
            if not c["text"].strip():
                print(f"FAIL {c['chunk_id']}: empty text"); ok = False
            if c["n_words"] > MAX_WORDS:
                print(f"FAIL {c['chunk_id']}: {c['n_words']} words > {MAX_WORDS}"); ok = False
            if not (1 <= c["page_start"] <= c["page_end"] <= n_pages):
                print(f"FAIL {c['chunk_id']}: pages {c['page_start']}-{c['page_end']} outside 1-{n_pages}"); ok = False
            if c["chunk_type"] not in ("clause", "table", "list"):
                print(f"FAIL {c['chunk_id']}: chunk_type {c['chunk_type']!r}"); ok = False
            split = not c["piece"].endswith("/1")
            if bool(c["parent_chunk_id"]) != split:
                print(f"FAIL {c['chunk_id']}: parent_chunk_id does not match piece {c['piece']}"); ok = False
        if ok:
            print(f"[ok] {pid}: {len(chunks)} chunks, fields, size cap, pages, ids all fine")
    return ok


def test_skips_are_declared_and_distinct_from_uncovered():
    """A skip needs a written reason, skipped pages must contribute no chunk, and Tata's
    unnumbered Preamble must be chunked (it is real policy text with no section number)."""
    ok = True
    for pid, cfg in CONFIG.items():
        chunks, rep = build_policy_chunks(pid)
        for pg, why in cfg.get("skip_pages", {}).items():
            if len(why.strip()) < 20:
                print(f"FAIL {pid}: skip_pages[{pg}] has no real reason"); ok = False
            if any(c["page_start"] <= pg <= c["page_end"] for c in chunks):
                print(f"FAIL {pid}: a chunk overlaps skipped page {pg}"); ok = False
        for pg, line, why in rep["rule_skipped_lines"]:
            if not why:
                print(f"FAIL {pid}: rule-skipped line without reason: {line!r}"); ok = False
        if rep["uncovered_lines"] and rep["rule_skipped_lines"] is rep["uncovered_lines"]:
            ok = False  # the two lists must never be the same thing
    tata, _ = build_policy_chunks("tata_medicare_plus")
    front = [c for c in tata if c["clause_id"] == "Front matter"]
    if not front or front[0]["page_start"] != 1 or front[0]["text_quality"] != "ocr":
        print("FAIL tata_medicare_plus: cover page not chunked as OCR front matter"); ok = False
    pre = [c for c in tata if c["clause_id"] == "Preamble"]
    if not pre or pre[0]["page_start"] != 2:
        print("FAIL tata_medicare_plus: Preamble not chunked from page 2"); ok = False
    if ok:
        print("[ok] skips all carry reasons, no chunk overlaps a skipped page, Tata cover chunked as OCR front matter, Preamble chunked (p2)")
    return ok


def test_cis():
    """CIS chunks: a summary, never authoritative; every line chunked; the UIN flag is false only
    where the insurer publishes a CIS UIN that differs from the wording's (Aspire); Tata's 13
    template rows are found; no documents without trustworthy rows get invented row labels."""
    ok = True
    for pid in CONFIG:
        chunks, rep = build_cis_chunks(pid)
        if rep["chunked_lines"] != rep["total_lines"]:
            print(f"FAIL {pid} CIS: {rep['chunked_lines']} of {rep['total_lines']} lines chunked"); ok = False
        ids = [c["chunk_id"] for c in chunks]
        if len(set(ids)) != len(ids):
            print(f"FAIL {pid} CIS: duplicate chunk_ids"); ok = False
        for c in chunks:
            if c["doc_type"] != "cis" or c["source_grade"] != "summary":
                print(f"FAIL {c['chunk_id']}: doc_type/source_grade"); ok = False
            if c["uin_matches_wording"] != (pid != "niva_aspire"):
                print(f"FAIL {c['chunk_id']}: uin_matches_wording={c['uin_matches_wording']}"); ok = False
            if c["n_words"] > MAX_WORDS or not c["text"].strip():
                print(f"FAIL {c['chunk_id']}: size/empty"); ok = False
            if (c["row_structure"] == "none") != (not rep["structured"]):
                print(f"FAIL {c['chunk_id']}: row_structure mismatch"); ok = False
    _, tata = build_cis_chunks("tata_medicare_plus")
    if tata["rows_found"] != list(range(1, 14)):
        print(f"FAIL tata CIS rows: {tata['rows_found']}"); ok = False
    if ok:
        print("[ok] CIS: all lines chunked, summary grade, UIN flag false only for Aspire, Tata rows 1-13")
    return ok


if __name__ == "__main__":
    results = [test_deterministic(), test_coverage_and_top_level_chunks(), test_chunk_invariants(),
               test_skips_are_declared_and_distinct_from_uncovered(), test_cis()]
    sys.exit(0 if all(results) else 1)
