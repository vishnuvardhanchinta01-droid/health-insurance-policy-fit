"""Which text extractor (pypdf or pdfplumber) each wording/CIS document uses.

The choice is pinned in manifest.csv (column `extractor`), measured once by the split-word
rate in docs/parse_comparison.md, so it is data about the document, not hidden in code.
A new insurer with no pin raises an error instead of silently defaulting."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
VALID = ("pypdf", "pdfplumber")


def pinned_extractor(policy_id, doc_type):
    with open(ROOT / "manifest.csv", newline="") as f:
        for row in csv.DictReader(f):
            if row["policy_id"] == policy_id and row["doc_type"] == doc_type and row.get("extractor"):
                if row["extractor"] not in VALID:
                    raise ValueError(f"manifest.csv: bad extractor {row['extractor']!r} for {policy_id}/{doc_type}")
                return row["extractor"]
    raise KeyError(f"no extractor pinned in manifest.csv for {policy_id}/{doc_type}")


def other_extractor(name):
    return "pdfplumber" if name == "pypdf" else "pypdf"


# ---------- per-page overrides ----------
# A page whose reading order the pinned extractor gets wrong can be re-read column by column. Declared
# here, per document and page, with the reason, and applied wherever pages are extracted
# (strip_headers.extract_pages), so the stored text and any in-memory fallback agree.
PAGE_OVERRIDES = {
    # Tata wording page 3 used to be re-read column by column from the OCR text layer. The whole Tata
    # wording is now re-read from the rendered pages (ocr_pages.py), which finds the columns itself, so
    # that override is gone. The mechanism stays for a native page that needs it.
}


def _lines_of(words, tol=2.5):
    lines, cur, cur_top = [], [], None
    for w in sorted(words, key=lambda w: (w["top"], w["x0"])):
        if cur and abs(w["top"] - cur_top) > tol:
            lines.append(cur)
            cur = []
        if not cur:
            cur_top = w["top"]
        cur.append(w)
    if cur:
        lines.append(cur)
    return [" ".join(x["text"] for x in sorted(l, key=lambda w: w["x0"])) for l in lines]


def columns_text(page, split_x, body_bottom):
    """Text of a two-column page read left column first, then right column, then the footer."""
    words = page.extract_words()
    body = [w for w in words if w["top"] < body_bottom]
    foot = [w for w in words if w["top"] >= body_bottom]
    left = [w for w in body if w["x0"] < split_x]
    right = [w for w in body if w["x0"] >= split_x]
    # The footer is boilerplate that strip_headers removes from every other page because its lines are
    # identical; this override breaks lines differently, so it would no longer be recognised. Keep only a
    # bare page number (the stripper keeps those on every page) and drop the rest.
    foot_lines = [l for l in _lines_of(foot) if len(l.strip()) <= 3]
    return "\n".join(_lines_of(left) + _lines_of(right) + foot_lines)


def apply_page_overrides(pid, dtype, pdf_path, pages):
    """pages: list of page texts (index 0 = page 1). Returns a copy with overridden pages replaced."""
    spec = PAGE_OVERRIDES.get((pid, dtype))
    if not spec:
        return pages
    import pdfplumber
    out = list(pages)
    with pdfplumber.open(str(pdf_path)) as pdf:
        for pg, o in spec.items():
            out[pg - 1] = columns_text(pdf.pages[pg - 1], o["split_x"], o["body_bottom"])
    return out
