#!/usr/bin/env python3
"""Phase 1, step 5: header/footer stripping for the wording and CIS documents.

Rate charts are already fully parsed into structured tables (step 3) and need
no stripping. This step cleans the wording and CIS PDFs so step 6's chunker
isn't tripped up by repeated letterhead/page-number noise.

A repeated-line candidate (same digit-normalised text on at least half the
pages, same heuristic as inventory.py) is only actually stripped if:
  (a) its content, ignoring a possibly-glued leading page number, is exactly
      the same text every time it occurs -- true boilerplate (company
      letterhead, website, "Sr. No. Title Description..." table header), or
  (b) it matches the literal pagination shape "Page N of M".
Otherwise it is KEPT even if it crossed the frequency threshold. This matters:
on Tata's CIS, "Section (#)" (digit-normalised) repeats on 5 of 7 pages, but
the actual text is "Section (2)", "Section (3)", "Section (4)", "Section (5)"
-- genuine CIS row content (which policy section a row maps to), not a
footer. Stripping it on frequency alone would have thrown away real data.

Line-level text comes from pypdf (same extractor as inventory.py) by default.
Niva Aspire's wording PDF is the one exception: pypdf splits words mid-token
there (confirmed: 164 such breaks across 36 pages, e.g. "Pr eamble" instead of
"Preamble", "IMPORT\nANT" instead of "IMPORTANT") -- a drop-cap/indent styling
quirk in that specific file that pypdf's line-break heuristic mishandles.
pdfplumber (already used for the rate charts) extracts the same pages cleanly,
so it's used for that one document only; pypdf stays the default everywhere
else, where it's already clean.

Run from the project folder:  python scripts/phase1/strip_headers.py
Writes data/parsed/stripped/<policy_id>_<doc_type>.jsonl (one page per line),
prints per-document stripping decisions, then runs a deterministic check pass
(verify_stripped) over every one of the 8 outputs -- not just the one that
was fixed -- before anything is reported done.
"""
import json
import logging
import re
from collections import defaultdict
from pathlib import Path

from glyphs import fold_ligatures

for _n in ("pypdf", "fontTools"):
    logging.getLogger(_n).setLevel(logging.ERROR)
from pypdf import PdfReader
import pdfplumber

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from extractors import pinned_extractor, apply_page_overrides

ROOT = Path(__file__).resolve().parent.parent.parent
RAW = ROOT / "data" / "raw"
OUT_DIR = ROOT / "data" / "parsed" / "stripped"

SCOPE = {
    "tata_medicare_plus": {"cis": "cis.pdf", "wording": "policy_wording.pdf", "uin": "TATHLIP21253V022021"},
    "care_classic": {"cis": "cis.pdf", "wording": "terms_effective_2025-04-09.pdf", "uin": "CHIHLIP26048V022526"},
    "niva_reassure": {"cis": "cis.pdf", "wording": "policy_wording.pdf", "uin": "NBHHLIP26050V042526"},
    # Aspire's CIS genuinely carries a different UIN than the wording -- the insurer publishes it
    # that way (see CLAUDE.md). CIS is summary-only and never used as ground truth, so this is
    # recorded as metadata, not treated as a UIN-mismatch error.
    "niva_aspire": {"cis": "cis.pdf", "wording": "policy_wording.pdf", "uin": "NBHHLIP26049V022526",
                     "cis_uin": "NBHHLIP26042V022526"},
}
# The extractor per document is pinned in manifest.csv (see extractors.py), not in this file.



def extract_pages(path, extractor, pid=None, dtype=None):
    """Page texts with the pinned extractor. If pid/dtype are given, per-page overrides declared in
    extractors.PAGE_OVERRIDES are applied on top."""
    if extractor == "pdfplumber":
        with pdfplumber.open(str(path)) as pdf:
            pages = [p.extract_text() or "" for p in pdf.pages]
    else:
        reader = PdfReader(str(path))
        pages = [p.extract_text() or "" for p in reader.pages]
    # pages that are OCR output (a scan, see scan_detect.py) are re-read with tesseract; native pages are not
    from ocr_pages import apply_ocr
    pages = apply_ocr(path, pages)
    if pid and dtype:
        pages = apply_page_overrides(pid, dtype, path, pages)
    import reading_order  # rules v4 F9: position order, only for policies listed in reading_order.OPT_IN (none of the build policies)
    if pid in reading_order.OPT_IN and extractor == "pypdf":
        pages = reading_order.reorder_document(path, pages, pid)
    return pages


def uin_source_text(path, pages):
    """Text to search for the UIN: the pages plus the footer lines cut from OCR pages (the UIN lives in
    the footer, which the OCR path removes from the body)."""
    from ocr_pages import footer_text
    return "\n".join(pages) + "\n" + footer_text(path)
UIN_RE = re.compile(r"[A-Z]{6,8}\d{5}V\d{6}")
LEADING_NUM_RE = re.compile(r"^\d+\s*")
TRAILING_NUM_RE = re.compile(r"\s*\d+$")
PAGE_OF_RE = re.compile(r"^Page \d+ of \d+\s*$")


def norm(line):
    return re.sub(r"\d+", "#", line.strip())


def core(line):
    """Line with a possibly-glued leading AND trailing page number removed, for
    grouping/comparison only -- the original line is what actually gets kept or
    dropped. Some documents glue the page number onto the front of the next line's
    text (Tata), others glue it onto the end of the footer text (Care Classic)."""
    s = LEADING_NUM_RE.sub("", line.strip(), count=1)
    return TRAILING_NUM_RE.sub("", s)


def strip_pages(pages, pid, dtype, doc_uin):
    """Pure function: page texts in, cleaned page rows out (plus the decisions made).
    Used by main() for the pinned extractor and by the chunker's fallback guard to re-strip
    the same document with the other extractor in memory."""
    n = len(pages)
    # candidate repeated lines, same frequency heuristic as inventory.py
    norm_counts = Counter_by_norm(pages)
    candidates = {key for key, c in norm_counts.items() if c >= max(2, n // 2)}

    strip_keys, keep_keys = set(), set()
    core_by_key = defaultdict(set)   # leading+trailing-glued-digits stripped
    raw_by_key = defaultdict(set)    # original line, whitespace-trimmed only
    for t in pages:
        for line in t.splitlines():
            if len(line.strip()) <= 3:
                continue
            c = core(line)
            key = norm(c)
            if key in candidates:
                core_by_key[key].add(c)
                raw_by_key[key].add(line.strip())

    for key in candidates:
        cores = core_by_key[key]
        if len(cores) == 1:
            strip_keys.add(key)  # identical once glued page numbers are ignored -- boilerplate
        elif all(PAGE_OF_RE.match(r) for r in raw_by_key[key]):
            strip_keys.add(key)  # pagination, text differs but shape is fixed
        else:
            keep_keys.add(key)  # looked repetitive but content actually varies

    out_rows = []
    removed_examples = defaultdict(list)
    for page_num, t in enumerate(pages, start=1):
        kept_lines = []
        for line in t.splitlines():
            if len(line.strip()) <= 3:
                kept_lines.append(line)
                continue
            key = norm(core(line))
            if key in strip_keys:
                if len(removed_examples[key]) < 2:
                    removed_examples[key].append((page_num, line.strip()))
                continue
            kept_lines.append(line)
        cleaned = "\n".join(kept_lines)
        out_rows.append({
            "policy_id": pid, "doc_type": dtype, "uin": doc_uin,
            "page": page_num, "text": fold_ligatures(cleaned),  # rules v2 F4: ﬁ -> fi
        })

    return out_rows, strip_keys, keep_keys, removed_examples, raw_by_key


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    for pid, info in SCOPE.items():
        expected_uin = info["uin"]
        for dtype in ("cis", "wording"):
            fname = info[dtype]
            path = RAW / pid / fname
            extractor = pinned_extractor(pid, dtype)
            pages = extract_pages(path, extractor, pid, dtype)
            n = len(pages)

            # confirm the UIN in this document matches the expected UIN for this doc (hard rule)
            doc_uin = info.get(f"{dtype}_uin", expected_uin)
            uins_seen = {m.group(0) for m in UIN_RE.finditer(uin_source_text(path, pages))}
            assert uins_seen == {doc_uin}, (
                f"{pid}/{dtype}: expected only UIN {doc_uin}, found {uins_seen}"
            )

            out_rows, strip_keys, keep_keys, removed_examples, raw_by_key = strip_pages(
                pages, pid, dtype, doc_uin)

            out_path = OUT_DIR / f"{pid}_{dtype}.jsonl"
            with open(out_path, "w") as f:
                for row in out_rows:
                    f.write(json.dumps(row) + "\n")

            before_chars = sum(len(t) for t in pages)
            after_chars = sum(len(r["text"]) for r in out_rows)
            print(f"=== {pid}/{dtype} ({n} pages) -> {out_path.relative_to(ROOT)} ===")
            print(f"  chars {before_chars} -> {after_chars} ({before_chars - after_chars} removed)")
            print(f"  STRIPPED ({len(strip_keys)} patterns):")
            for key in strip_keys:
                ex_page, ex_line = removed_examples[key][0]
                print(f"    p{ex_page}: {ex_line!r}")
            if keep_keys:
                print(f"  KEPT despite repeating (content actually varies, {len(keep_keys)} patterns):")
                for key in keep_keys:
                    variants = sorted(raw_by_key[key])[:3]
                    print(f"    pattern {key!r} -- variants seen: {variants}")
            print()


from collections import Counter


def Counter_by_norm(pages):
    counts = Counter()
    for t in pages:
        keys = set()
        for line in t.splitlines():
            if len(line.strip()) <= 3:
                continue
            keys.add(norm(core(line)))
        counts.update(keys)
    return counts


MID_WORD_RE = re.compile(r"\b\w{1,3}\n\w{1,4}\b")
KNOWN_BAD_ASPIRE_FRAGMENTS = ["Pr eamble", "IMPORT\nANT", "Standar\nd Definitions", "Ac\ncident"]
# content markers that must survive stripping -- if these vanish, something was over-stripped
CONTENT_MARKERS = {
    ("tata_medicare_plus", "cis"): [r"Section \(\d+\)"],
    ("care_classic", "cis"): [r"\d+\.\d+\.\d+"],
    ("niva_aspire", "cis"): [r"\d+\.\d+\.\d+"],
}


def verify_stripped():
    """Independent, deterministic re-check of every stripped output -- reloads the
    jsonl files and the raw PDFs fresh rather than reusing main()'s in-memory state."""
    print("=" * 70)
    print("VERIFY: deterministic recheck of all 8 stripped documents")
    print("=" * 70)
    all_ok = True
    for pid, info in SCOPE.items():
        for dtype in ("cis", "wording"):
            doc_uin = info.get(f"{dtype}_uin", info["uin"])
            out_path = OUT_DIR / f"{pid}_{dtype}.jsonl"
            rows = [json.loads(l) for l in open(out_path)]
            label = f"{pid}/{dtype}"
            problems = []

            uins = {r["uin"] for r in rows}
            if uins != {doc_uin}:
                problems.append(f"UIN mismatch: expected {{{doc_uin}}}, found {uins}")

            fname = info[dtype]
            extractor = pinned_extractor(pid, dtype)
            raw_pages = extract_pages(RAW / pid / fname, extractor, pid, dtype)

            # a page that's empty after stripping is only a problem if the SOURCE page had
            # substantial content -- some pages are genuinely near-blank dividers/title pages
            # (e.g. care_classic wording p1 is just the UIN footer banner, nothing else)
            over_stripped = [
                r["page"] for r in rows
                if not r["text"].strip() and len(raw_pages[r["page"] - 1].strip()) > 150
            ]
            if over_stripped:
                problems.append(f"empty cleaned text on pages {over_stripped}, but source page had real content")

            before = sum(len(t) for t in raw_pages)
            after = sum(len(r["text"]) for r in rows)
            reduction = (before - after) / before if before else 0
            if reduction > 0.4:
                problems.append(f"removed {reduction:.0%} of characters -- looks like over-stripping")

            full_cleaned = "\n".join(r["text"] for r in rows)
            for pattern in CONTENT_MARKERS.get((pid, dtype), []):
                if not re.search(pattern, full_cleaned):
                    problems.append(f"content marker {pattern!r} is MISSING after stripping")

            mid_word_hits = len(MID_WORD_RE.findall(full_cleaned))
            note = f"mid-word-break heuristic hits: {mid_word_hits}"
            if pid == "niva_aspire" and dtype == "wording":
                found_bad = [frag for frag in KNOWN_BAD_ASPIRE_FRAGMENTS if frag in full_cleaned]
                if found_bad:
                    problems.append(f"known pypdf split artifacts still present: {found_bad}")
                note += " (expect 0 -- this is the document that was switched to pdfplumber)"

            status = "FAIL" if problems else "ok"
            if problems:
                all_ok = False
            print(f"[{status}] {label}: reduction={reduction:.1%}, {note}")
            for p in problems:
                print(f"    - {p}")

    print("=" * 70)
    print("ALL CHECKS PASSED" if all_ok else "SOME CHECKS FAILED -- see above")
    print("=" * 70)
    return all_ok


if __name__ == "__main__":
    main()
    verify_stripped()
