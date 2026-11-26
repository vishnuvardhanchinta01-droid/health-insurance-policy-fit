#!/usr/bin/env python3
"""Phase 1, step 6: independent cross-check of the chunks against a plain pdfplumber extraction.

For each policy, pdfplumber's extract_text() of every page is tokenised (lower case, letters and digits,
2+ characters). Two checks, neither using anything from the chunker:
  precision  for each chunk: the share of its words that occur on the pages the chunk says it comes from
             (low = the chunk holds words that are not on its pages: garbled, repaired or misattributed text)
  recall     for each page: the share of the page's words that occur in some chunk of that page
             (low = text of the page is in no chunk: lost). A heading's number and title count as held by
             its chunk (clause_id, title); tokens on half the pages or more (the banner) are ignored.
Words are compared as a SET per page (order does not matter, so Care's interleaved columns are fine).
Native policies (Care, ReAssure, Aspire) are checked in full. Tata's wording is OCR output (the plain
pdfplumber text is the old OCR layer, which has its own errors), so for Tata the numbers are printed for
information only and a hand-readable sample of 20 chunks is written for checking against the PDF.

Time-boxed on purpose: a screening tool, not a proof. Run:  .venv/bin/python scripts/phase1/crosscheck.py
Writes data/parsed/crosscheck_overlap.csv and data/parsed/crosscheck_tata_sample.md.
"""
import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pdfplumber
from chunk_config import CONFIG, ROOT

OUT = ROOT / "data" / "parsed"
LOW = 0.95
TOKEN = re.compile(r"[a-z0-9]{2,}")


def tokens(text):
    return TOKEN.findall(text.lower())


def page_token_sets(pdf_path):
    with pdfplumber.open(str(pdf_path)) as pdf:
        return {i + 1: set(tokens(p.extract_text() or "")) for i, p in enumerate(pdf.pages)}


def load_chunks(pid):
    return [json.loads(l) for l in open(OUT / "chunks" / f"{pid}.jsonl")]


def check(pid):
    pages = page_token_sets(CONFIG[pid]["wording_pdf"])
    chunks = load_chunks(pid)
    # page boilerplate (the UIN / product-name banner) is stripped on purpose: tokens on half the pages or more
    banner = {t for t in set().union(*pages.values())
              if sum(1 for ps in pages.values() if t in ps) >= max(2, len(pages) // 2)}
    rows, covered = [], defaultdict(set)
    for c in chunks:
        pset = set().union(*(pages.get(p, set()) for p in range(c["page_start"], c["page_end"] + 1)))
        toks = tokens(c["text"])
        found = [t for t in toks if t in pset]
        missing = sorted({t for t in toks if t not in pset})
        # a heading's number and title are held in clause_id / title, not repeated in the body text
        held = set(toks) | set(tokens(c["title"] or "")) | set(tokens(c["clause_id"]))
        for p in range(c["page_start"], c["page_end"] + 1):
            covered[p] |= held
        rows.append({"policy_id": pid, "chunk_id": c["chunk_id"], "pages": f"{c['page_start']}-{c['page_end']}",
                     "words": len(toks), "overlap": round(len(found) / len(toks), 3) if toks else 1.0,
                     "text_quality": c["text_quality"], "missing_sample": " ".join(missing[:8])})
    page_rows = []
    for p, pset in sorted(pages.items()):
        pset = pset - banner
        if pset:
            page_rows.append((p, len(pset), round(len(pset & covered.get(p, set())) / len(pset), 3)))
    return rows, page_rows


def tata_sample(rows, chunks):
    """20 chunks: the 6 with the lowest tesseract confidence, 4 read from the file's own text layer (pages 5, 15,
    17, 18: no confidence exists, so they are always shown), then 10 spread evenly over the rest in order."""
    tess = [c for c in chunks if c["ocr_source"] == "tesseract"]
    lowest = sorted(tess, key=lambda c: (c["ocr_mean_conf"], c["chunk_id"]))[:6]
    layer = [c for c in chunks if c["ocr_source"] == "text_layer"]
    step = max(len(layer) // 4, 1)
    layer = [layer[i * step] for i in range(4)] if len(layer) >= 4 else layer
    rest = [c for c in chunks if c not in lowest and c not in layer]
    spread = [rest[int(i * len(rest) / 10)] for i in range(10)]
    ov = {r["chunk_id"]: r["overlap"] for r in rows}
    lines = ["# Tata wording: 20 chunks to check by eye against the PDF",
             "", "Six lowest tesseract confidence, four read from the file's own text layer (no confidence), ten spread "
             "over the document. For each: the printed page to look at, the chunk text as stored, and where the text came "
             "from. Mark any chunk whose text differs from the page in a way that changes the meaning.", ""]
    for n, c in enumerate(lowest + layer + spread, 1):
        kind = ("lowest tesseract confidence" if c in lowest else "text layer (no scan image on the page)"
                if c in layer else "spread sample")
        lines += [f"## {n}. `{c['chunk_id'].split(':', 2)[2]}` ({kind})",
                  f"- pdf page(s): {c['page_start']}" + (f"-{c['page_end']}" if c['page_end'] != c['page_start'] else ""),
                  f"- section: {' > '.join(c['section_path'])}",
                  f"- source: {c['ocr_engine']}; mean word confidence {c['ocr_mean_conf']}; words {c['n_words']}; "
                  f"flags {c['quality_flags']}; overlap with the PDF's own text layer {ov.get(c['chunk_id'])} (info only)",
                  "", "```", c["text"][:900] + (" ..." if len(c["text"]) > 900 else ""), "```", ""]
    (OUT / "crosscheck_tata_sample.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    all_rows = []
    for pid in CONFIG:
        rows, page_rows = check(pid)
        native = pid != "tata_medicare_plus"
        all_rows += rows
        bands = [sum(1 for r in rows if r["overlap"] >= t) for t in (0.99, 0.95, 0.90, 0.80)]
        print(f"\n=== {pid} ({'native' if native else 'OCR: information only'}) : {len(rows)} chunks")
        print(f"  chunks with overlap >=0.99: {bands[0]}   >=0.95: {bands[1]}   >=0.90: {bands[2]}   >=0.80: {bands[3]}")
        low = sorted((r for r in rows if r["overlap"] < LOW), key=lambda r: r["overlap"])
        print(f"  precision: {len(low)} chunk(s) below {LOW}" + (" (listed)" if native else ""))
        if native:
            for r in low:
                print(f"    {r['overlap']:.3f} {r['chunk_id'].split(':', 2)[2]:16} p{r['pages']:7} {r['text_quality']:8} "
                      f"{r['words']:3}w  missing: {r['missing_sample']}")
        lowp = [(p, n, v) for p, n, v in page_rows if v < LOW]
        print(f"  recall: {len(lowp)} page(s) below {LOW}: {[(p, v) for p, n, v in lowp][:12]}")
        if pid == "tata_medicare_plus":
            tata_sample(rows, load_chunks(pid))
    with open(OUT / "crosscheck_overlap.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
        w.writeheader()
        w.writerows(all_rows)
    print(f"\nwrote {OUT.relative_to(ROOT)}/crosscheck_overlap.csv and crosscheck_tata_sample.md")


if __name__ == "__main__":
    main()
