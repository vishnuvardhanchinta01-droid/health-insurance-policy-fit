#!/usr/bin/env python3
"""Phase 1, step 1: look at every page of the four policies' PDFs before choosing a parser.

For each page we record how much text there is, how many images, how many price-like numbers,
and which lines repeat on most pages (headers/footers that must be stripped before chunking).
Run from the project folder:  python scripts/phase1/inventory.py
Writes data/parsed/inventory.csv and prints a short summary.

Scan/OCR detection (added after the Tata wording turned out to be an OCR'd scan): three per-page
flags, each a separate piece of evidence, plus a combined one.
  ocr_producer     the file's Producer/Creator names an OCR tool ("Paper Capture", "ClearScan", ...)
  clearscan_fonts  the page's text uses font names like "Calibri-8025" (a family name plus a 3-5 digit
                   suffix), which is how Acrobat's ClearScan/Paper Capture names the fonts it invents
  fullpage_image   an image covering at least 80% of the page (the scan itself, under the text layer)
  ocr_page         at least two of the three signals (the pages the OCR path re-reads). ClearScan also
                   turns some scanned pages into synthetic vector glyphs with no image, so the image alone
                   is not required.
Native PDFs should have none of these. The summary lists the flagged pages of every file.
"""
import csv
import logging
import re
from collections import Counter
from pathlib import Path

for _n in ("pypdf", "fontTools"):
    logging.getLogger(_n).setLevel(logging.ERROR)
from pypdf import PdfReader
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent.parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "parsed" / "inventory.csv"

# policy_id -> files in scope (doc_type is taken from the file role)
SCOPE = {
    "tata_medicare_plus": {"cis": "cis.pdf", "wording": "policy_wording.pdf", "rate_chart": "rate_chart.pdf"},
    "care_classic": {"cis": "cis.pdf", "wording": "terms_effective_2025-04-09.pdf", "rate_chart": "rate_chart.pdf"},
    "niva_reassure": {"cis": "cis.pdf", "wording": "policy_wording.pdf", "rate_chart": "rate_chart.pdf"},
    "niva_aspire": {"cis": "cis.pdf", "wording": "policy_wording.pdf", "rate_chart": "rate_chart.pdf"},
}
from scan_detect import OCR_TOOL_RE, page_flags


PRICE = re.compile(r"\b\d{1,3}(?:,\d{2,3})+\b")  # 12,482 or 1,35,280


def norm(line):
    return re.sub(r"\d+", "#", line.strip())


rows, summary = [], []
for pid, files in SCOPE.items():
    for dtype, fname in files.items():
        path = RAW / pid / fname
        if not path.exists():
            print(f"MISSING {path}")
            continue
        reader = PdfReader(str(path))
        texts, imgs = [], []
        for p in reader.pages:
            texts.append(p.extract_text() or "")
            try:
                imgs.append(len(p.images))
            except Exception:
                imgs.append(-1)
        n = len(texts)
        meta = reader.metadata
        producer = f"{(meta.producer if meta else '') or ''} | {(meta.creator if meta else '') or ''}"
        ocr_producer = bool(OCR_TOOL_RE.search(producer))
        flags = page_flags(path, ocr_producer)
        # lines that appear (digits ignored) on at least half the pages = header/footer candidates
        counts = Counter()
        for t in texts:
            counts.update({norm(l) for l in t.splitlines() if len(l.strip()) > 3})
        repeated = [l for l, c in counts.most_common(8) if c >= max(2, n // 2)]
        scanned = 0
        for i, t in enumerate(texts, 1):
            chars = len(t)
            prices = len(PRICE.findall(t))
            suspicious = chars < 80 and imgs[i - 1] != 0
            scanned += suspicious
            rows.append({"policy_id": pid, "doc_type": dtype, "file": fname, "page": i,
                         "chars": chars, "images": imgs[i - 1], "price_numbers": prices,
                         "maybe_scanned": suspicious, "producer": producer.strip(" |"),
                         "ocr_producer": ocr_producer, "clearscan_fonts": flags[i - 1][0],
                         "fullpage_image": flags[i - 1][1], "ocr_page": flags[i - 1][2]})
        tot_prices = sum(r["price_numbers"] for r in rows if r["file"] == fname and r["policy_id"] == pid)
        summary.append((pid, dtype, n, sum(len(t) for t in texts), tot_prices, scanned, repeated[:3]))

OUT.parent.mkdir(parents=True, exist_ok=True)
with open(OUT, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)

print(f"{'policy':<20}{'type':<11}{'pages':>6}{'chars':>9}{'prices':>8}{'scan?':>6}  repeated lines (digits shown as #)")
for pid, dtype, n, chars, prices, scanned, rep in summary:
    print(f"{pid:<20}{dtype:<11}{n:>6}{chars:>9}{prices:>8}{scanned:>6}  {rep}")
print(f"\nWrote {OUT.relative_to(ROOT)} ({len(rows)} pages)")

print("\nScan/OCR flags per file (pages listed are 1-based)")
print(f"{'policy':<20}{'type':<11}{'producer flag':>14}  {'clearscan fonts':<22}{'full-page image':<22}ocr_page")
def pages_of(pid, fname, key):
    ps = [r["page"] for r in rows if r["policy_id"] == pid and r["file"] == fname and r[key]]
    return "-" if not ps else (f"{len(ps)} pages" if len(ps) > 6 else ",".join(map(str, ps)))
for pid, files in SCOPE.items():
    for dtype, fname in files.items():
        fr = [r for r in rows if r["policy_id"] == pid and r["file"] == fname]
        if not fr:
            continue
        print(f"{pid:<20}{dtype:<11}{str(fr[0]['ocr_producer']):>14}  {pages_of(pid, fname, 'clearscan_fonts'):<22}"
              f"{pages_of(pid, fname, 'fullpage_image'):<22}{pages_of(pid, fname, 'ocr_page')}")
print("producers:", {(r['policy_id'], r['doc_type']): r['producer'][:50] for r in rows if r['page'] == 1})
