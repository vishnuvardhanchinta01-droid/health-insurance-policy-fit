#!/usr/bin/env python3
"""Phase 1, step 6: Tata's wording is an OCR'd scan (Acrobat "Paper Capture"), re-read with tesseract.

Tests, in the order the owner asked for:
  1. Excl01..Excl18 each appear exactly once as a clause, on the right page (table printed to check by eye).
  2. No chunk of any policy contains "Registered Office" (footer block stripped on OCR pages).
  3. The Obesity chunk (Excl06, pages 11-12) contains all four co-morbidities.
  4. "Medical Exclusions" / "Non-Medical Exclusions": once under Standard Exclusions and once under Specific
     Exclusions (the document has two of each, one per parent); no fake sections such as 3.1-3.4.
  5. Excl14's chunk does not hold Excl11 text; every exclusion chunk mentions only its own code.
Plus: the scan detector flags exactly Tata's wording, the layout cutter only cuts through blank space and
keeps reading order, every Tata chunk carries the OCR engine and a confidence, native chunks do not.

Run from the project folder:  .venv/bin/python tests/phase1/test_tata_ocr.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "phase1"))

import chunk_build
from chunk_config import CONFIG

# page of each code in the PDF's printed page numbers (checked against the rendered pages 9-13)
EXPECTED_PAGE = {1: 9, 2: 10, 3: 11, 4: 11, 5: 11, 6: 11, 7: 12, 8: 12, 9: 12, 10: 13, 11: 13,
                 12: 12, 13: 12, 14: 12, 15: 12, 16: 12, 17: 12, 18: 12}
COMORBIDITIES = ["cardiomyopathy", "coronary", "sleep apnea", "diabetes"]

_memo = {}


def tata():
    if "t" not in _memo:
        _memo["t"] = chunk_build.build_policy_chunks("tata_medicare_plus")
    return _memo["t"]


def excl_code(chunk):
    m = re.search(r"\.Excl(\d+)$", chunk["clause_id"])
    return int(m.group(1)) if m else None


def test_exclusion_codes():
    chunks, _ = tata()
    by_code = {}
    for c in chunks:
        k = excl_code(c)
        if k is not None:
            by_code.setdefault(k, []).append(c)
    ok = True
    print("\n  Excl code | page | chunk_id | title | OCR conf")
    for code in range(1, 19):
        cs = by_code.get(code, [])
        ids = {c["clause_id"] for c in cs}
        if len(ids) != 1:
            print(f"FAIL Excl{code:02d}: {len(ids)} clauses {sorted(ids)} (want exactly 1)"); ok = False
            continue
        c = cs[0]
        pages = f"p{c['page_start']}" + (f"-{c['page_end']}" if c["page_end"] != c["page_start"] else "")
        print(f"  Excl{code:02d}     | {pages:6} | {', '.join(x['chunk_id'].split(':', 2)[2] for x in cs):15} | "
              f"{c['title'][:40]:40} | {c['ocr_mean_conf']}")
        if c["page_start"] != EXPECTED_PAGE[code]:
            print(f"FAIL Excl{code:02d}: on page {c['page_start']}, expected {EXPECTED_PAGE[code]}"); ok = False
    extra = sorted(set(by_code) - set(range(1, 19)))
    if extra:
        print(f"FAIL unexpected exclusion codes: {extra}"); ok = False
    if ok:
        print("[ok] Excl01-Excl18 each appear exactly once, on the expected page")
    return ok


def test_no_footer_anywhere():
    """No Tata chunk contains the footer block, in any field (also the glued 'RegisteredOffice' form).
    Scope is Tata only: Care's Annexure V genuinely prints Care's own registered-office line (native text)."""
    chunks, _ = tata()
    ok = True
    for c in chunks:
        for field in ("text", "text_raw", "search_text", "header_text"):
            flat = re.sub(r"[^a-z]", "", (c[field] or "").lower())
            for marker in ("registeredoffice", "peninsulabusinesspark", "customersupportno", "irdaofindiaregistration"):
                if marker in flat:
                    print(f"FAIL {c['chunk_id']}: footer text ({marker}) in {field}"); ok = False
    if ok:
        print(f"[ok] none of the {len(chunks)} Tata chunks contains 'Registered Office' or the rest of the footer block")
    return ok


def test_obesity():
    chunks, _ = tata()
    ob = [c for c in chunks if c["clause_id"] == "3.Excl06"]
    text = " ".join(c["text"] for c in ob).lower()
    missing = [w for w in COMORBIDITIES if w not in re.sub(r"\s+", " ", text)]
    ok = not missing and ob and ob[0]["page_start"] == 11 and max(c["page_end"] for c in ob) == 12
    if not ok:
        print(f"FAIL Obesity chunk: missing {missing}, pages {[(c['page_start'], c['page_end']) for c in ob]}")
    else:
        print("[ok] Obesity chunk (pages 11-12) contains all four co-morbidities")
    return bool(ok)


def test_groups_and_no_fake_sections():
    _, rep = tata()
    sec3 = rep["tree"][3]
    ok = True
    ids = [n["id"] for n in sec3]
    if ids != ["3.i", "3.ii"]:
        print(f"FAIL section 3 children are {ids}, expected ['3.i', '3.ii'] (fake sections such as 3.1-3.4?)"); ok = False
    titles = {n["id"]: [c["title"] for c in n["children"]] for n in sec3}
    want = {"3.i": ["Exclusions with waiting periods", "Medical Exclusions", "Non-Medical Exclusions"],
            "3.ii": ["Medical Exclusions", "Non-Medical Exclusions"]}
    if titles != want:
        print(f"FAIL groups: {titles}"); ok = False
    flat = []

    def walk(ns):
        for n in ns:
            flat.append(n["title"])
            walk(n["children"])
    walk(sec3)
    for t in ("Medical Exclusions", "Non-Medical Exclusions"):
        if flat.count(t) != 2:
            print(f"FAIL {t!r} appears {flat.count(t)} times in section 3 (once under Standard, once under Specific)"); ok = False
    if ok:
        print("[ok] section 3: Standard / Specific groups; 'Medical' and 'Non-Medical Exclusions' once under each; no fake 3.1-3.4")
    return ok


def test_codes_do_not_leak():
    chunks, _ = tata()
    ok = True
    for c in chunks:
        own = excl_code(c)
        if own is None:
            continue
        mentioned = {int(x) for x in re.findall(r"Excl\s?(\d{1,2})", c["text"])}
        if mentioned - {own}:
            print(f"FAIL {c['chunk_id']}: mentions codes {sorted(mentioned - {own})}"); ok = False
    e14 = " ".join(c["text"] for c in chunks if c["clause_id"] == "3.Excl14").lower()
    if "excluded providers" in e14 or "excl11" in e14.replace(" ", "") or "breach of law" in e14:
        print("FAIL Excl14 chunk holds Excl10/Excl11 text"); ok = False
    if ok:
        print("[ok] each exclusion chunk mentions only its own code; Excl14 holds no Excl11 text")
    return ok


def test_tata_structure_on_ocr_path():
    """Definitions, Benefits, General Terms, Claims and the Annexure were built from the old text layer and
    are re-checked on the OCR path: complete and in order, each node exactly once, no duplicate ids."""
    import collections
    from chunk_quality import walk_all
    chunks, rep = tata()
    tree = rep["tree"]
    ok = True
    d1, d2 = tree[1][0]["children"], tree[1][1]["children"]
    if [c["id"] for c in d1] != [f"1.i.{n}" for n in range(1, 40)] or [c["id"] for c in d2] != [f"1.ii.{n}" for n in range(1, 6)]:
        print("FAIL definitions are not 1.i.1-39 and 1.ii.1-5 in order"); ok = False
    if [c["id"] for c in tree[2]] != [f"2.B{n}" for n in range(1, 15)]:
        print(f"FAIL benefits: {[c['id'] for c in tree[2]]}"); ok = False
    if [c["id"] for c in tree[4]] != [f"4.{n}" for n in range(1, 23)]:
        print(f"FAIL general terms: {[c['id'] for c in tree[4]]}"); ok = False
    if [c["id"] for c in tree[5]] != [f"5.{n}" for n in range(1, 6)]:
        print(f"FAIL claims: {[c['id'] for c in tree[5]]}"); ok = False
    top = [n["number"] for n in rep["top_walk"]]
    if top != ["Front matter", "Preamble", 1, 2, 3, 4, 5, 6, "Annexure A"]:
        print(f"FAIL top level: {top}"); ok = False
    sec5 = next(n for n in rep["top_walk"] if n["number"] == 5)
    if sec5["title"] != "Claims Procedure and Claims Payment":
        print(f"FAIL section 5 title {sec5['title']!r}"); ok = False
    ann = [c for c in chunks if c["clause_id"].startswith("Annexure A") or any("Annexure" in p for p in c["section_path"][:1])]
    if not ann or not all(c["text_quality"] == "ocr" for c in ann):
        print("FAIL Annexure A has no OCR chunks"); ok = False
    for pid in CONFIG:
        from chunk_section_tree import build_policy_tree
        pt = build_policy_tree(pid, CONFIG[pid])
        ids = [n.get("id") or str(n["number"]) for n in walk_all(pt.top_walk, pt.tree)]
        dup = [k for k, v in collections.Counter(ids).items() if v > 1]
        if dup:
            print(f"FAIL {pid}: duplicate node ids {dup}"); ok = False
    if ok:
        print(f"[ok] Tata on the OCR path: definitions 1.i 1-39 + 1.ii 1-5, benefits B1-B14, general terms 4.1-4.22, "
              f"claims 5.1-5.5, Annexure A ({len(ann)} chunks); no duplicate node ids in any policy")
    return ok


def test_scan_detection():
    from scan_detect import ocr_page_numbers
    ok = True
    flagged = {}
    for pid, cfg in CONFIG.items():
        for name, path in (("wording", cfg["wording_pdf"]), ("cis", ROOT / "data" / "raw" / pid / "cis.pdf")):
            flagged[(pid, name)] = ocr_page_numbers(path)
    if flagged[("tata_medicare_plus", "wording")] != list(range(1, 27)):
        print(f"FAIL Tata wording flagged pages: {flagged[('tata_medicare_plus', 'wording')]}"); ok = False
    others = {k: v for k, v in flagged.items() if k != ("tata_medicare_plus", "wording") and v}
    if others:
        print(f"FAIL native files flagged as scans: {others}"); ok = False
    if ok:
        print("[ok] scan detector: Tata wording pages 1-26 flagged; the other 7 wording/CIS files not flagged")
    return ok


def test_layout_cutter():
    from PIL import Image, ImageDraw
    import ocr_pages as o

    def page(draw_fn, size=(1200, 1000)):
        img = Image.new("L", size, 255)
        draw_fn(ImageDraw.Draw(img))
        return img

    def text_block(d, x0, y0, x1, y1):  # lines of 'ink'
        for y in range(y0, y1, 30):
            d.rectangle([x0, y, x1, y + 16], fill=0)

    ok = True
    # two columns: left read before right, nothing cut through ink
    img = page(lambda d: (text_block(d, 100, 100, 500, 800), text_block(d, 640, 100, 1040, 800)))
    b = o.xy_blocks(img, (0, 0, 1200, 1000))
    if len(b) != 2 or not (b[0][0] < b[1][0]) or b[0][2] > 640 or b[1][0] < 500:
        print(f"FAIL two columns: {b}"); ok = False
    # heading across both columns, then two columns: heading first, then left, then right
    img = page(lambda d: (d.rectangle([100, 60, 1040, 90], fill=0), text_block(d, 100, 160, 500, 800),
                          text_block(d, 640, 160, 1040, 800)))
    b = o.xy_blocks(img, (0, 0, 1200, 1000))
    if len(b) != 3 or not (b[0][1] < b[1][1] and b[1][0] < b[2][0]):
        print(f"FAIL heading + columns: {b}"); ok = False
    # columns above and a full-width table below: columns first, then the table
    img = page(lambda d: (text_block(d, 100, 60, 500, 400), text_block(d, 640, 60, 1040, 400),
                          d.rectangle([100, 470, 1040, 900], outline=0, width=3), text_block(d, 120, 490, 1020, 880)))
    b = o.xy_blocks(img, (0, 0, 1200, 1000))
    if len(b) != 3 or not (b[0][0] < b[1][0] and b[2][1] > b[0][3]):
        print(f"FAIL columns + table: {b}"); ok = False
    # a gap that lines up across both columns but is small is NOT a break (reading order must not change)
    img = page(lambda d: (text_block(d, 100, 60, 500, 440), text_block(d, 100, 460, 500, 900),
                          text_block(d, 640, 60, 1040, 440), text_block(d, 640, 460, 1040, 900)))
    b = o.xy_blocks(img, (0, 0, 1200, 1000))
    if len(b) != 2:
        print(f"FAIL small aligned gap split the page into {len(b)} blocks"); ok = False
    # page-number rule
    w = {"text": "12", "abs_left": 1000, "width": 40, "abs_top": 2260}
    if not o.is_page_number(w, 2550, 3300, 2300) or o.is_page_number({**w, "text": "A12"}, 2550, 3300, 2300) \
            or o.is_page_number({**w, "abs_left": 200}, 2550, 3300, 2300) \
            or o.is_page_number({**w, "abs_top": 800}, 2550, 3300, 2300):
        print("FAIL page-number rule"); ok = False
    if ok:
        print("[ok] layout cutter: columns left-then-right, spanning heading first, columns then table, small aligned gap ignored")
    return ok


def test_ocr_metadata():
    chunks, _ = tata()
    ok = True
    for c in chunks:
        src = c["ocr_source"]
        if c["text_quality"] != "ocr" or src not in ("tesseract", "text_layer", "mixed"):
            print(f"FAIL {c['chunk_id']}: text_quality={c['text_quality']} ocr_source={src}"); ok = False
            continue
        if src == "tesseract" and not (str(c["ocr_engine"]).startswith("tesseract") and c["ocr_mean_conf"] is not None):
            print(f"FAIL {c['chunk_id']}: tesseract chunk without engine/confidence"); ok = False
        if src == "text_layer" and not ("text layer" in c["ocr_engine"] and c["ocr_mean_conf"] is None):
            print(f"FAIL {c['chunk_id']}: text-layer chunk should name the text layer and have no confidence"); ok = False
        if c["ocr_mean_conf"] is not None and c["ocr_low_confidence"] != (c["ocr_mean_conf"] < chunk_build.OCR_LOW_CONF):
            print(f"FAIL {c['chunk_id']}: ocr_low_confidence inconsistent"); ok = False
    for pid in ("care_classic", "niva_reassure", "niva_aspire"):
        cs, _ = chunk_build.build_policy_chunks(pid)
        if any(c["ocr"] or c["text_quality"] == "ocr" for c in cs):
            print(f"FAIL {pid}: native chunks marked as OCR"); ok = False
    if ok:
        import collections
        n = collections.Counter(c["ocr_source"] for c in chunks)
        print(f"[ok] all {len(chunks)} Tata chunks are class ocr with a source ({dict(n)}); tesseract chunks carry "
              f"engine + confidence, text-layer chunks name the layer; native chunks are not marked OCR")
    return ok


def test_page_source_arbitration():
    """Per page: tesseract wherever the page has a scan image; the file's own text layer only on the ClearScan
    vector-glyph pages (no image) where it reads better. Measured on Tata: pages 5, 15, 17, 18."""
    import ocr_pages as o
    from scan_detect import has_scan_image
    pdf = CONFIG["tata_medicare_plus"]["wording_pdf"]
    src = {pg: o.cached_ocr_page(pdf, pg)["source"] for pg in range(1, 27)}
    ok = True
    layer = sorted(pg for pg, s in src.items() if s == "text_layer")
    if layer != [5, 15, 17, 18]:
        print(f"FAIL text-layer pages are {layer}, expected [5, 15, 17, 18]"); ok = False
    if any(has_scan_image(pdf, pg) for pg in layer):
        print("FAIL a page with a scan image was read from the text layer"); ok = False
    chunks, _ = tata()
    c = next(c for c in chunks if c["clause_id"] == "4.15")   # Nomination, page 17-18: garbled when OCR'd
    flat = " ".join(c["text"].split()).lower()
    if "policyholder" not in flat or "nomination" not in flat:
        print("FAIL 4.15 (pages 17-18) should read cleanly from the text layer"); ok = False
    if ok:
        print("[ok] page source: text layer only on pages 5, 15, 17, 18 (no scan image, better real-word rate); "
              "4.15 reads cleanly")
    return ok


if __name__ == "__main__":
    results = [test_exclusion_codes(), test_no_footer_anywhere(), test_obesity(), test_groups_and_no_fake_sections(),
               test_codes_do_not_leak(), test_tata_structure_on_ocr_path(), test_scan_detection(), test_layout_cutter(), test_ocr_metadata(),
               test_page_source_arbitration()]
    sys.exit(0 if all(results) else 1)
