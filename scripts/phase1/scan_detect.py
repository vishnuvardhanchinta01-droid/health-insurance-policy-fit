"""Which pages of a PDF are OCR output (a scan) rather than a native text layer.

Three separate signals per page, so each is evidence on its own:
  ocr_producer     the file's Producer/Creator names an OCR tool ("Adobe Acrobat ... Paper Capture")
  clearscan_fonts  the page's text uses invented font names like "Calibri-8025" or "*Tahoma-7925"
  fullpage_image   an image covering at least 80% of the page (the scan under the text layer)
A page is an OCR page if at least two of the three hold (ClearScan turns some scanned pages into
synthetic vector glyphs with no image, so the image alone is not required).
Used by inventory.py (report) and ocr_pages.py (which pages to re-read).
"""
import logging
import re

for _n in ("pypdf", "fontTools"):
    logging.getLogger(_n).setLevel(logging.ERROR)
import pdfplumber
from pypdf import PdfReader

OCR_TOOL_RE = re.compile(r"paper capture|clearscan|\bocr\b|abbyy|finereader|tesseract|omnipage", re.I)
CLEARSCAN_FONT_RE = re.compile(r"^\*?[A-Za-z][A-Za-z ]*(?:-[A-Za-z]+)*-\d{3,5}$")  # "Calibri-8025", "*Tahoma-7925"
FULLPAGE_FRACTION = 0.8


def producer_of(path):
    meta = PdfReader(str(path)).metadata
    return f"{(meta.producer if meta else '') or ''} | {(meta.creator if meta else '') or ''}".strip(" |")


def page_flags(path, ocr_producer):
    """Per page: (clearscan_fonts, fullpage_image, ocr_page)."""
    out = []
    with pdfplumber.open(str(path)) as pdf:
        for pg in pdf.pages:
            area = pg.width * pg.height
            fullpage = any((im["x1"] - im["x0"]) * (im["bottom"] - im["top"]) >= FULLPAGE_FRACTION * area
                           for im in pg.images)
            fonts = {c["fontname"].split("+")[-1] for c in pg.chars}
            clearscan = any(CLEARSCAN_FONT_RE.match(f) for f in fonts)
            out.append((clearscan, fullpage, (ocr_producer + clearscan + fullpage) >= 2))
    return out


_CACHE = {}


def flags_cached(path):
    """[(clearscan_fonts, fullpage_image, ocr_page)] per page, cached per file."""
    key = str(path)
    if key not in _CACHE:
        _CACHE[key] = page_flags(path, bool(OCR_TOOL_RE.search(producer_of(path))))
    return _CACHE[key]


def ocr_page_numbers(path):
    """1-based page numbers flagged as OCR pages."""
    return [i + 1 for i, f in enumerate(flags_cached(path)) if f[2]]


def has_scan_image(path, page_no):
    """True if the page carries a full-page image (a scan under the text layer)."""
    return flags_cached(path)[page_no - 1][1]
