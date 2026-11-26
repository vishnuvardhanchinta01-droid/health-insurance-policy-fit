#!/usr/bin/env python3
"""Phase 1: re-read OCR-output pages (see scan_detect.py) by rendering them and running tesseract.

Why: Tata's wording is an Acrobat "Paper Capture" scan. Its text layer is the OCR of 2025 with errors
("Exel 01", "Obe sit y-rel a te d", "Ill." for "III."), and its columns come out in the wrong order.
Re-reading the rendered page with a current engine, one column at a time, gives a text layer we control
and can score. Native pages never take this path.

Steps for one page:
  1. Render at 300 dpi (pypdfium2; no poppler needed), grey scale.
  2. Footer: OCR the bottom band, find the footer block ("Registered Office ... UIN ...") and the page
     number, and cut the body above them. The footer text is kept separately (the UIN is read from it).
  3. Layout: recursive XY cut. A column gutter is a strictly empty vertical strip; where a page mixes two
     text columns with full-width tables or headings, blank horizontal gaps separate the regions. Every cut
     goes through blank pixels only. No fixed x or y: every page is measured.
  4. OCR each block with tesseract --psm 6 (one uniform block), TSV output for word confidences.
  5. Reading order: left before right, top before bottom, as the cuts were made.
Results are cached on disk (data/parsed/ocr/), keyed by file hash + tesseract version + dpi, so reruns
are identical and fast. The cache is a derived artefact, not a source of truth.

Run for one page to look at it:  .venv/bin/python scripts/phase1/ocr_pages.py tata_medicare_plus 3
"""
import csv
import hashlib
import io
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pypdfium2 as pdfium
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent.parent
CACHE_DIR = ROOT / "data" / "parsed" / "ocr"
DPI = 300
PIPELINE_VERSION = 5   # bump when the layout/footer/rotation logic changes: part of the cache key
TESSERACT = "tesseract"
INK = 150               # grey level below which a pixel counts as ink
VALLEY_MAX_INK = 0.004  # a gutter column has under 0.4% ink over the body height (text columns have ~14%)
VALLEY_MIN_PX = 8       # ... and is at least this wide (8 px = 2 pt at 300 dpi)
CORE_INK = 0.001        # the empty core of a gutter, where the cut goes
FOOTER_RE = re.compile(r"registered office|customer support|visit us at|irda of india|\bcin\b|"
                       r"\buin\b|peninsula business|solicitation|mumbai-? ?\d{6}|general insurance company limited", re.I)
PAGE_NO_RE = re.compile(r"^\W*\d{1,3}\W*$")

_VERSION = []


def tesseract_version():
    if not _VERSION:
        out = subprocess.run([TESSERACT, "--version"], capture_output=True, text=True)
        first = (out.stdout or out.stderr).splitlines()[0].strip()
        _VERSION.append(first)  # "tesseract 5.5.1"
    return _VERSION[0]


def render(pdf_path, page_no, dpi=DPI):
    pdf = pdfium.PdfDocument(str(pdf_path))
    try:
        return pdf[page_no - 1].render(scale=dpi / 72).to_pil().convert("L")
    finally:
        pdf.close()


# ---------- tesseract ----------

def run_tesseract(img, psm=6):
    """OCR an image; returns a list of word dicts: text, conf, left, top, width, height, line_key."""
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / "in.png"
        img.save(src, dpi=(DPI, DPI))
        out = subprocess.run([TESSERACT, str(src), "stdout", "--psm", str(psm), "--dpi", str(DPI), "-l", "eng", "tsv"],
                             capture_output=True, text=True, check=True).stdout
    words = []
    for r in csv.DictReader(io.StringIO(out), delimiter="\t", quoting=csv.QUOTE_NONE):
        if r["level"] != "5" or not (r["text"] or "").strip():
            continue
        words.append({"text": r["text"].strip(), "conf": float(r["conf"]), "left": int(r["left"]),
                      "top": int(r["top"]), "width": int(r["width"]), "height": int(r["height"]),
                      "line_key": (int(r["block_num"]), int(r["par_num"]), int(r["line_num"]))})
    return words


def words_to_lines(words, x_off=0, y_off=0):
    """Group tesseract words into lines (by its own line ids), top to bottom. Each line:
    {"text", "conf" (mean word confidence), "n_words", "top", "left"}."""
    groups = {}
    for w in words:
        groups.setdefault(w["line_key"], []).append(w)
    lines = []
    for ws in groups.values():
        ws = sorted(ws, key=lambda w: w["left"])
        lines.append({"text": " ".join(w["text"] for w in ws),
                      "conf": round(sum(w["conf"] for w in ws) / len(ws), 1), "n_words": len(ws),
                      "top": min(w["top"] for w in ws) + y_off, "left": ws[0]["left"] + x_off})
    return sorted(lines, key=lambda l: (l["top"], l["left"]))


# ---------- footer ----------

def find_footer_top(img):
    """y (pixels) where the footer block / page number starts, or None. Looks only at the bottom 38%
    of the page and only for lines that read like footer boilerplate or a bare page number."""
    W, H = img.size
    y0 = int(H * 0.62)
    band = img.crop((0, y0, W, H))
    lines = words_to_lines(run_tesseract(band), 0, y0)
    tops = [l["top"] for l in lines if FOOTER_RE.search(l["text"]) or PAGE_NO_RE.match(l["text"])]
    footer = [l for l in lines if l["top"] >= (min(tops) - 4 if tops else H + 1)]
    return (min(tops) - 6 if tops else None), [l["text"] for l in footer]


# ---------- layout: recursive XY cut ----------
# Every cut goes through blank space only (no ink), so no glyph is ever sliced. Vertical cuts (column
# gutters) are tried first; a horizontal cut is only tried when no vertical one exists, and the two halves
# of a vertical cut are never cut horizontally again (a paragraph gap that happens to line up across both
# columns must not reorder the page). Thresholds are measured from the page, nothing is a fixed x or y.
VGAP = 8            # a column gutter is at least 8 px (2 pt at 300 dpi) of no ink
HGAP = 28           # a horizontal break between blocks is at least 28 px of no ink. Measured on Tata: a
                    # paragraph gap that lines up across both columns is <= 16 px, a real break above a
                    # table or heading is >= 33 px
MIN_SIDE = 0.15     # each side of a vertical cut holds at least 15% of the ink width
MAX_DEPTH = 8


def _bin(img, box):
    return img.crop(box).point(lambda v: 255 if v < INK else 0)


def _profile(binimg, axis):
    w, h = binimg.size
    row = binimg.resize((w, 1) if axis == "x" else (1, h), Image.BOX)
    return [v / 255.0 for v in row.tobytes()]


def _blank_runs(prof, lo, hi, min_len, limit=0.0005):
    out, start = [], None
    for k in range(lo, hi + 1):
        empty = prof[k] <= limit
        if empty and start is None:
            start = k
        if (not empty or k == hi) and start is not None:
            end = k if not empty else k + 1
            if end - start >= min_len:
                out.append((start, end))
            start = None
    return out


def xy_blocks(img, box, allow_h=True, depth=0):
    """Ordered leaf boxes (x0, y0, x1, y1) of a region, reading order: left before right, top before bottom."""
    x0, y0, x1, y1 = box
    b = _bin(img, box)
    px, py = _profile(b, "x"), _profile(b, "y")
    xs = [k for k, v in enumerate(px) if v > 0]
    ys = [k for k, v in enumerate(py) if v > 0]
    if not xs:
        return []
    l, r, t, bt = xs[0], xs[-1], ys[0], ys[-1]
    tight = (x0 + l, y0 + t, x0 + r + 1, y0 + bt + 1)
    if depth >= MAX_DEPTH:
        return [tight]
    span = r - l
    runs = _blank_runs(px, l + int(0.10 * span), r - int(0.10 * span), VGAP)
    if runs:
        a, c = max(runs, key=lambda q: q[1] - q[0])
        cut = (a + c) // 2
        left_ink = sum(1 for k in range(l, cut) if px[k] > 0)
        right_ink = sum(1 for k in range(cut, r + 1) if px[k] > 0)
        if min(left_ink, right_ink) >= MIN_SIDE * max(span, 1):
            return (xy_blocks(img, (x0 + l, y0 + t, x0 + cut, y0 + bt + 1), False, depth + 1) +
                    xy_blocks(img, (x0 + cut, y0 + t, x0 + r + 1, y0 + bt + 1), False, depth + 1))
    if allow_h:
        hruns = _blank_runs(py, t + 10, bt - 10, HGAP)
        if hruns:
            a, c = max(hruns, key=lambda q: q[1] - q[0])
            cut = (a + c) // 2
            return (xy_blocks(img, (x0 + l, y0 + t, x0 + r + 1, y0 + cut), True, depth + 1) +
                    xy_blocks(img, (x0 + l, y0 + cut, x0 + r + 1, y0 + bt + 1), True, depth + 1))
    return [tight]


def upright(img):
    """A landscape render of a portrait-sized document is a rotated table: try both quarter turns and keep
    the one tesseract reads with the higher mean word confidence. Portrait pages are left alone."""
    W, H = img.size
    if W <= H:
        return img, 0
    best = None
    for rot in (90, 270):
        cand = img.rotate(-rot, expand=True)  # PIL rotates counter-clockwise; -rot = clockwise
        words = run_tesseract(cand.resize((cand.size[0] // 2, cand.size[1] // 2)))
        conf = sum(w["conf"] for w in words) / len(words) if words else 0
        if best is None or conf > best[0]:
            best = (conf, rot, cand)
    return best[2], best[1]


def is_page_number(w, W, H, body_bottom):
    """A bare 1-3 digit word near the horizontal centre of the page (middle third), in the last ~90 px of the body."""
    cx = w["abs_left"] + w["width"] / 2
    return (re.fullmatch(r"\d{1,3}", w["text"]) is not None and 0.33 * W <= cx <= 0.67 * W
            and w["abs_top"] >= body_bottom - 90)


def ocr_page(pdf_path, page_no):
    """Uncached OCR of one page -> dict(text, lines[{text,conf,n_words,block}], footer[], blocks[], mean_conf)."""
    img, rotated = upright(render(pdf_path, page_no))
    W, H = img.size
    footer_top, footer_lines = find_footer_top(img)
    body_bottom = footer_top if footer_top else H
    body_top = int(H * 0.012)
    blocks = xy_blocks(img, (0, body_top, W, body_bottom))
    lines, all_words = [], []
    for bi, (bx0, by0, bx1, by1) in enumerate(blocks):
        crop = img.crop((bx0, by0, bx1, by1))
        padded = Image.new("L", (crop.size[0] + 60, crop.size[1] + 60), 255)
        padded.paste(crop, (30, 30))
        words = run_tesseract(padded)
        for w in words:  # absolute page coordinates, to recognise the page number
            w["abs_left"], w["abs_top"] = w["left"] + bx0 - 30, w["top"] + by0 - 30
        dropped = [w for w in words if is_page_number(w, W, H, body_bottom)]
        footer_lines += [w["text"] for w in dropped]
        words = [w for w in words if w not in dropped]
        all_words += words
        for l in words_to_lines(words, bx0 - 30, by0 - 30):
            lines.append({**l, "block": bi})
    text = "\n".join(l["text"] for l in lines)
    conf = round(sum(w["conf"] for w in all_words) / len(all_words), 1) if all_words else None
    return {"page": page_no, "text": text, "lines": lines, "footer": footer_lines,
            "blocks": [list(b) for b in blocks], "mean_conf": conf, "n_words": len(all_words), "rotated": rotated}


STRAY_UNDERSCORE_RE = re.compile(r"(^|\s)_+(?=[A-Za-z0-9(])|(^|\s)_+(?=\s|$)")


def clean_line(text):
    """Remove OCR debris that is never part of the wording: a lone underscore or one glued to the front
    of a word ("6. _Cashless facility", "c. _ If any ..."), which comes from table rules / list markers."""
    out = STRAY_UNDERSCORE_RE.sub(lambda m: m.group(1) or m.group(2) or "", text)
    return re.sub(r"\s{2,}", " ", out).strip()


CONTACT_START_RE = re.compile(r"^registered\s*(office\b.*)?$|^registered office", re.I)  # not "registered and qualified..."
CONTACT_EVIDENCE_RE = re.compile(r"peninsula|customer support|irda of india|\bcin\b|24x7", re.I)
CONTACT_END_RE = re.compile(r"subject matter of solicitation", re.I)


def split_contact_block(lines):
    """The company contact block (Registered Office, customer support, IRDA, CIN, UIN) can also sit inside
    the page body, as on Tata's cover, in narrow cells. It is the same boilerplate as the footer: return
    (lines without it, the lines removed). The block runs from the line starting "Registered" up to the
    mandatory solicitation notice (which stays), or to the end of the page."""
    start = next((k for k, l in enumerate(lines)
                  if CONTACT_START_RE.match(l["text"])
                  and any(CONTACT_EVIDENCE_RE.search(x["text"]) for x in lines[k:k + 12])), None)
    if start is None:
        return lines, []
    end = next((k for k in range(start, len(lines)) if CONTACT_END_RE.search(lines[k]["text"])), len(lines))
    return lines[:start] + lines[end:], [l["text"] for l in lines[start:end]]


def clean_result(res):
    """Applied when a cached page is READ, so fixing the cleaner never needs the OCR to be rerun."""
    lines = [{**l, "text": clean_line(l["text"])} for l in res["lines"]]
    lines = [l for l in lines if l["text"]]
    lines, moved = split_contact_block(lines)
    return {**res, "lines": lines, "text": "\n".join(l["text"] for l in lines), "footer": res["footer"] + moved}


# ---------- which text to trust on a page: tesseract, or the file's own text layer ----------
# On a page WITH a scan image, the text layer is the old OCR of that scan and tesseract's reading of the
# render is better (measured on Tata: 20 of 22 image pages). On a page WITHOUT one (ClearScan replaced the
# scan with synthetic vector glyphs), the text layer is the text the glyphs were drawn from, while OCR of
# the invented glyph shapes is poor ("dolicy n the 2vent of Jeath"). So for pages without an image the two
# readings are compared by the share of their tokens that are real words and the better one is used. The
# text layer is read in the block order the XY cut found, so its columns are not interleaved.
LAYER_MARGIN = 0.01
_MEMO = {}


def _vocab_rate(text, dictionary):
    toks = [w for w in re.findall(r"[a-z]+", text.lower()) if len(w) >= 3]
    return sum(1 for w in toks if w in dictionary) / max(len(toks), 1)


LAYER_X_TOLERANCES = (3, 4, 5, 6, 8)  # pdfplumber splits a word where a gap exceeds this; justified lines stretch it


def layer_lines(pdf_path, page_no, blocks, dictionary=None):
    """Text-layer words of the page grouped into lines, block by block (blocks are pixel boxes at DPI). Justified
    lines can be letter-spaced in the layer, so several word-gap tolerances are tried and the one whose text has
    the highest share of real words wins (ties go to the smaller tolerance)."""
    if dictionary:
        cands = [_layer_lines_at(pdf_path, page_no, blocks, t) for t in LAYER_X_TOLERANCES]
        return max(cands, key=lambda ls: round(_vocab_rate("\n".join(l["text"] for l in ls), dictionary), 3))
    return _layer_lines_at(pdf_path, page_no, blocks, LAYER_X_TOLERANCES[0])


def _layer_lines_at(pdf_path, page_no, blocks, x_tol):
    import pdfplumber
    k = 72.0 / DPI
    with pdfplumber.open(str(pdf_path)) as pdf:
        words = pdf.pages[page_no - 1].extract_words(x_tolerance=x_tol)
    body_bottom = max((b[3] for b in blocks), default=0) * k
    out = []
    for bi, (x0, y0, x1, y1) in enumerate(blocks):
        inside = [w for w in words if x0 * k - 2 <= (w["x0"] + w["x1"]) / 2 <= x1 * k + 2
                  and y0 * k - 2 <= (w["top"] + w["bottom"]) / 2 <= y1 * k + 2]
        # a bare page number near the middle of the page, at the foot of the body
        inside = [w for w in inside if not (re.fullmatch(r"\d{1,3}", w["text"]) and w["top"] >= body_bottom - 22
                                            and 0.33 * 612 <= (w["x0"] + w["x1"]) / 2 <= 0.67 * 612)]
        groups, cur, cur_top = [], [], None
        for w in sorted(inside, key=lambda w: (w["top"], w["x0"])):
            if cur and abs(w["top"] - cur_top) > 3:
                groups.append(cur); cur = []
            if not cur:
                cur_top = w["top"]
            cur.append(w)
        if cur:
            groups.append(cur)
        for g in groups:
            g = sorted(g, key=lambda w: w["x0"])
            out.append({"text": " ".join(w["text"] for w in g), "conf": None, "n_words": len(g),
                        "top": round(g[0]["top"] / k), "left": round(g[0]["x0"] / k), "block": bi})
    return out


def arbitrate(pdf_path, page_no, res):
    """Choose tesseract or the text layer for this page (see the comment above). Adds res["source"]."""
    from scan_detect import has_scan_image
    from chunk_quality import load_dictionary
    res = {**res, "source": "tesseract"}
    if has_scan_image(pdf_path, page_no) or res.get("rotated"):
        return res
    dictionary, _ = load_dictionary()
    if not dictionary:
        return res  # no dictionary on this machine: keep tesseract
    lines = layer_lines(pdf_path, page_no, res["blocks"], dictionary)
    lines, moved = split_contact_block([{**l} for l in lines])
    text = "\n".join(l["text"] for l in lines)
    if _vocab_rate(text, dictionary) > _vocab_rate(res["text"], dictionary) + LAYER_MARGIN:
        return {**res, "lines": lines, "text": text, "mean_conf": None, "n_words": sum(l["n_words"] for l in lines),
                "source": "text_layer", "footer": res["footer"] + moved}
    return res


def cached_ocr_page(pdf_path, page_no):
    key = (str(pdf_path), page_no)
    if key not in _MEMO:
        _MEMO[key] = arbitrate(pdf_path, page_no, clean_result(_cached_ocr_page_raw(pdf_path, page_no)))
    return _MEMO[key]


def _cached_ocr_page_raw(pdf_path, page_no):
    key = hashlib.sha256(Path(pdf_path).read_bytes()).hexdigest()[:12]
    ver = re.sub(r"[^0-9.]", "", tesseract_version())
    f = CACHE_DIR / f"{key}_t{ver}_d{DPI}_v{PIPELINE_VERSION}_p{page_no:03d}.json"
    if f.exists():
        return json.loads(f.read_text())
    res = ocr_page(pdf_path, page_no)
    res["engine"] = tesseract_version()
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(res, ensure_ascii=False, indent=0, sort_keys=True))
    return res


# ---------- used by the pipeline ----------

def apply_ocr(pdf_path, pages):
    """pages: list of page texts. Replaces every OCR-flagged page with its OCR text (body only)."""
    from scan_detect import ocr_page_numbers
    out = list(pages)
    for pg in ocr_page_numbers(pdf_path):
        out[pg - 1] = cached_ocr_page(pdf_path, pg)["text"]
    return out


def footer_text(pdf_path):
    """Footer lines of every OCR page, joined: used to read the UIN that the body no longer carries."""
    from scan_detect import ocr_page_numbers
    return "\n".join(l for pg in ocr_page_numbers(pdf_path) for l in cached_ocr_page(pdf_path, pg)["footer"])


def line_confidence(pdf_path):
    """{(page, line_text): mean word confidence} for every OCR line (used to score chunks)."""
    from scan_detect import ocr_page_numbers
    out = {}
    for pg in ocr_page_numbers(pdf_path):
        for l in cached_ocr_page(pdf_path, pg)["lines"]:
            out[(pg, l["text"].strip())] = (l["conf"], l["n_words"])
    return out


def ocr_summary(pdf_path):
    """{"engine", "pages": {page: mean conf}, "line_conf": {(page, line): (conf, n_words)}} for the OCR
    pages of a PDF, or None if it has none. Used to put the engine and a confidence on every chunk."""
    from scan_detect import ocr_page_numbers
    pgs = ocr_page_numbers(pdf_path)
    if not pgs:
        return None
    pages, lc, engine, source = {}, {}, None, {}
    for pg in pgs:
        r = cached_ocr_page(pdf_path, pg)
        engine = r.get("engine", engine)
        pages[pg] = r["mean_conf"]
        source[pg] = r["source"]
        for l in r["lines"]:
            if l["conf"] is not None:
                lc[(pg, l["text"].strip())] = (l["conf"], l["n_words"])
    return {"engine": engine, "pages": pages, "line_conf": lc, "source": source}


if __name__ == "__main__":
    pid, page = sys.argv[1], int(sys.argv[2])
    from strip_headers import SCOPE, RAW
    res = ocr_page(RAW / pid / SCOPE[pid]["wording"], page)
    print(f"{tesseract_version()}  blocks={len(res['blocks'])} {res['blocks'][:6]}  words={res['n_words']}  mean conf={res['mean_conf']}")
    print("footer lines cut:", res["footer"])
    print(res["text"])
