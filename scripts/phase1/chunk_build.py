#!/usr/bin/env python3
"""Phase 1, step 6: build the actual chunks (data/parsed/chunks/<policy_id>.jsonl).

The section tree (chunk_section_tree.py) says WHERE each clause starts; this file
turns each tree node's own body lines into one or more chunks.

Rules, in plain words:
  * One chunk per tree node that has body text. A node that is only a heading with
    children (e.g. "3.1 Standard Exclusions" with nothing of its own) has no text, so
    it gets no chunk; its children carry the content.
  * Cap of MAX_WORDS (about 300) per chunk. A longer node is split at "rows" (a line
    that starts with a serial number or list marker) when it has them, otherwise at
    line boundaries, preferring a line that ends a sentence. A table repeats its
    header row at the top of every piece after the first, so a piece read alone still
    says what its columns mean.
  * A split node's pieces are chunk_id "<node id>~k", each with parent_chunk_id =
    "<node id>" (the whole clause; that id is NOT itself a chunk). An unsplit node's
    chunk_id is just "<node id>" and parent_chunk_id is null.
  * Output is deterministic: no timestamps, no set/dict-order dependence, fixed key
    order. Rerunning gives byte-identical files (tests/phase1/test_chunk_build.py).
  * Coverage is counted from the stripped pages, independently of the tree, so a line
    that silently went missing breaks an identity check instead of hiding.

Run from the project folder:  python scripts/phase1/chunk_build.py
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from chunk_config import CONFIG, ROOT
from chunk_section_tree import TOC_LINE_RE, apply_corrections
from chunk_guard import resolve_policy_tree
from chunk_quality import (walk_all, garble_score, collapse_verified_runs, build_vocab, build_word_counts,
                           segment_unverified_runs, segment_glued_tokens, load_dictionary, single_letter_runs,
                           collapse_fragment_runs, GARBLE_THRESHOLD,
                           build_standard_excl_table, apply_standard_table, assign_chunk_ids)

OUT_DIR = ROOT / "data" / "parsed" / "chunks"
MAX_WORDS = 300

# a line that begins a new row/item: "12 BABY FOOD", "a. text", "(ii) text", "• text"
ROW_START_RE = re.compile(r"^(\d{1,3}[.)]?|\(?[a-z]{1,4}[.)]|\([ivx]+\)|[•▪\-–])\s+\S")
# words that show up in the header row of a table
TABLE_HEADER_RE = re.compile(
    r"\b(Sr\.?|Sl\.?|SN)\s*No\b|Hospital Name|Centre\s+Address|Office Details|"
    r"Name\s+.*Address|Jurisdiction|Plan Type|Particulars|Sum Insured\s+.*Waiting", re.I)
SENTENCE_END_RE = re.compile(r"[.:;?!)]$")


def words(text):
    return len(text.split())


def nid(node):
    """Stable id of a tree node. Top-level nodes carry 'number'; children carry 'id'."""
    return node.get("id") or str(node["number"])


def label(node):
    if "id" in node:
        return f"{node['id']} {node['title']}".strip()
    num, title = node["number"], node["title"]
    if isinstance(num, int):
        return f"{num}. {title}"
    return title if num == title else f"{num} - {title}"


def node_lines(node):
    """The node's own text lines with their pages. A node whose title fell back to a bare
    'ExclNN' keeps its heading sentence as the first body line (the title could not use
    it, but it is real content)."""
    lines = list(node.get("body_lines", []))
    pages = list(node.get("body_pages", []))
    assert len(lines) == len(pages), f"{nid(node)}: body_lines and body_pages out of step"
    if node.get("heading_in_body") and node.get("heading_line"):
        lines.insert(0, node["heading_line"])
        pages.insert(0, node["page"])
    return lines, pages


# ---------- classify and split ----------

def make_blocks(lines, strict):
    """Group lines into blocks that must not be torn apart. If the node has row markers
    (>=2), a block runs from one marker to the next; otherwise every line is its own block.
    strict=True (prose and lists): a marker only starts a row if the previous line finished
    a sentence, so "45 days, the Company..." wrapped onto a new line is not mistaken for
    item 45. strict=False (tables): rows rarely end in punctuation, so the marker alone counts."""
    def is_start(i):
        if not ROW_START_RE.match(lines[i]):
            return False
        return (not strict) or i == 0 or bool(SENTENCE_END_RE.search(lines[i - 1].strip()))

    starts = [i for i in range(len(lines)) if is_start(i)]
    if len(starts) < 2:
        return [[i] for i in range(len(lines))], False
    blocks, cur = [], []
    for i in range(len(lines)):
        if is_start(i) and cur:
            blocks.append(cur)
            cur = []
        cur.append(i)
    if cur:
        blocks.append(cur)
    return blocks, True


def classify(node, lines):
    """clause | list | table. Heuristic and deliberately simple (documented limitation:
    a small table inside a clause body is not typed separately; it is split by the same
    word cap)."""
    if not lines:
        return "clause", 0
    if node.get("table"):  # F3: a pdfplumber table; every row line already carries its headers
        return "table", 0
    head = lines[:3]
    hdr = next((i + 1 for i, l in enumerate(head) if TABLE_HEADER_RE.search(l)), 0)
    serial = sum(1 for l in lines if re.match(r"^\d{1,3}\s+\S", l))
    if hdr or (len(lines) >= 8 and serial / len(lines) >= 0.5):
        return "table", (hdr or 1)
    markers = sum(1 for l in lines if ROW_START_RE.match(l))
    if markers >= 3 and markers / len(lines) >= 0.3:
        return "list", 0
    return "clause", 0


def pack(lines, blocks, backoff, header_words):
    """Greedy packing of blocks into pieces of <= MAX_WORDS (counting the repeated header).
    backoff=True (not tables): if a piece would end mid-sentence, hand its trailing lines to
    the next piece, as long as the piece keeps at least half its budget."""
    budget = MAX_WORDS - header_words
    wc = [words(l) for l in lines]
    flat = []
    for b in blocks:  # a block longer than the budget is torn into single lines
        if sum(wc[i] for i in b) > budget:
            flat.extend([i] for i in b)
        else:
            flat.append(b)
    pieces, cur, cur_w = [], [], 0
    for b in flat:
        bw = sum(wc[i] for i in b)
        if cur and cur_w + bw > budget:
            if backoff and not SENTENCE_END_RE.search(lines[cur[-1]].strip()):
                # back up to the last line that ends a sentence, if that keeps >= half the piece
                for k in range(len(cur) - 1, -1, -1):
                    if SENTENCE_END_RE.search(lines[cur[k]].strip()):
                        if sum(wc[i] for i in cur[:k + 1]) >= budget / 2:
                            pieces.append(cur[:k + 1])
                            cur = cur[k + 1:]
                            cur_w = sum(wc[i] for i in cur)
                        break
                else:
                    pass
                if cur_w + bw > budget and cur:
                    pieces.append(cur)
                    cur, cur_w = [], 0
            else:
                pieces.append(cur)
                cur, cur_w = [], 0
        cur = cur + list(b)
        cur_w += bw
    if cur:
        pieces.append(cur)
    return pieces


# ---------- one policy ----------

def section_paths(top_walk, tree):
    """node chunk-id -> list of labels from the top-level section down to the node."""
    out = {}

    def rec(children, path):
        for n in children:
            p = path + [label(n)]
            out[id(n)] = p
            rec(n["children"], p)

    for sec in top_walk:
        out[id(sec)] = [label(sec)]
        rec(tree[sec["number"]], [label(sec)])
    return out


def ocr_fields(ocr, piece_idx, lines, pages):
    """OCR metadata for a piece. A piece from OCR pages is class "ocr". Per page the text came from tesseract
    (with word confidences) or, on ClearScan vector-glyph pages where it read better, from the file's own text
    layer (an Acrobat Paper Capture OCR product, no confidence available). ocr_source says which; the
    confidence is the word-weighted mean over the piece's tesseract lines (the page mean stands in for a line
    merged by the anchor step), or None if every line came from the text layer."""
    empty = {"ocr": False, "ocr_engine": None, "ocr_source": None, "ocr_mean_conf": None,
             "ocr_min_line_conf": None, "ocr_low_confidence": False}
    pgs = {pages[i] for i in piece_idx} & set(ocr["pages"]) if ocr else set()
    if not pgs:
        return empty
    sources = {ocr["source"][p] for p in pgs}
    tot = n = 0.0
    low = 100.0
    for i in piece_idx:
        pg = pages[i]
        if pg not in pgs or ocr["source"][pg] != "tesseract":
            continue
        conf, w = ocr["line_conf"].get((pg, lines[i].strip()), (ocr["pages"][pg], max(len(lines[i].split()), 1)))
        tot += conf * w
        n += w
        low = min(low, conf)
    mean = round(tot / n, 1) if n else None
    engine = (ocr["engine"] if sources == {"tesseract"} else
              "pdf text layer (Acrobat Paper Capture)" if sources == {"text_layer"} else
              f"{ocr['engine']} + pdf text layer")
    return {"ocr": True, "ocr_engine": engine,
            "ocr_source": "tesseract" if sources == {"tesseract"} else "text_layer" if sources == {"text_layer"} else "mixed",
            "ocr_mean_conf": mean, "ocr_min_line_conf": round(low, 1) if n else None,
            "ocr_low_confidence": bool(mean is not None and mean < OCR_LOW_CONF)}


OCR_LOW_CONF = 85.0  # mean word confidence below this marks a chunk ocr_low_confidence


def make_chunk(pid, uin, node, path, k, m, piece_idx, lines, pages, ctype, header_n, repair, res, vocab,
               meta=None, seg=None, ocr=None):
    header_lines = lines[:header_n] if (ctype == "table" and k > 1) else []
    src = [lines[i] for i in piece_idx]
    raw = "\n".join(header_lines + src)
    flat = " ".join(header_lines + src)
    repaired = collapse_verified_runs(flat, vocab) if repair else None
    if repaired is not None and repaired == " ".join(flat.split()):
        repaired = None  # nothing but whitespace changed -> no repaired text claimed
    final = repaired if repaired is not None else flat
    score = garble_score(final)
    # a letter-spaced run that could not be verified stays in the text, so the piece is suspect
    # whatever its overall garble ratio (a long piece can hide a few such runs under the threshold)
    leftover_runs = len(single_letter_runs(final.split())) if repair else 0
    search_text = collapse_fragment_runs(segment_unverified_runs(flat, *seg) if (repair and seg) else flat)
    n_glued = 0
    if seg:  # glued words ("consultationor"): pieces appended to the search text only
        search_text, n_glued = segment_glued_tokens(search_text, *seg)
    ocr_f = ocr_fields(ocr, piece_idx, lines, pages)
    flags = ([("garble score")] if score >= GARBLE_THRESHOLD else []) + \
            (["unverified letter-spaced run left as extracted"] if leftover_runs else []) + \
            (["replacement characters (corrupted glyphs)"] if "\ufffd" in raw else [])
    meta = meta or {"doc_type": "wording", "source_grade": "authoritative", "uin_matches_wording": True}
    base = node["chunk_id"]
    split = m > 1
    pg = [pages[i] for i in piece_idx]
    return {
        "chunk_id": f"{base}~{k}" if split else base,
        "parent_chunk_id": base if split else None,
        "piece": f"{k}/{m}",
        "policy_id": pid,
        "uin": uin,
        "doc_type": meta["doc_type"],
        "source_grade": meta["source_grade"],
        "uin_matches_wording": meta["uin_matches_wording"],
        "section_path": path,
        "clause_id": nid(node),
        "title": node["title"],
        "title_quality": node.get("title_quality", "ok"),
        "title_source": node.get("title_source", "document"),
        "chunk_type": ctype,
        "page_start": min(pg),
        "page_end": max(pg),
        "header_text": f"{pid} | " + " > ".join(path),
        "text": repaired if repaired is not None else raw,
        "text_raw": raw,
        "text_repaired": repaired,
        # OCR output is its own class ("ocr"); the signals that would have made it "suspect" stay in
        # quality_flags so nothing is lost by the change of class
        "text_quality": "ocr" if ocr_f["ocr"] else ("suspect" if flags else "ok"),
        "quality_reason": (f"ocr ({ocr_f['ocr_engine']}" + (f", mean word confidence {ocr_f['ocr_mean_conf']})" if ocr_f['ocr_mean_conf'] is not None else ")")
                           if ocr_f["ocr"] else (flags[0] if flags else None)),
        "quality_flags": flags,
        **ocr_f,
        "garble_score": round(score, 3),
        "search_text": search_text,
        "search_tokens_split": n_glued,
        "header_repeated": bool(header_lines),
        "extractor": res.extractor,
        "extractor_fallback": res.fallback,
        "n_words": words(raw),
        "n_source_lines": len(src),
    }


def build_policy_chunks(pid):
    """Returns (chunks, report). `report` carries coverage numbers and per-node counts."""
    cfg = CONFIG[pid]
    res = resolve_policy_tree(pid)  # pinned extractor, or the other one if the guard objects
    pt = res.pt
    nodes = walk_all(pt.top_walk, pt.tree)
    uin = res.rows[0]["uin"]

    # titles: remember which headings fell back (their sentence goes into the body), then
    # let the standard exclusion-code table fill in a real title where it can.
    for n in nodes:
        if n.get("title_quality") == "fallback":
            n["heading_in_body"] = True
        # an exclusion's statement is often its heading line ("vi. Treatment for, alcoholism ... (Code- Excl 12)"),
        # with no body at all: without this it would have no chunk and its text would exist nowhere
        if ".Excl" in n.get("id", "") and n.get("heading_line"):
            n["heading_in_body"] = True
    from ocr_pages import ocr_summary
    ocr = ocr_summary(cfg["wording_pdf"])
    apply_standard_table(nodes, STANDARD_TABLE(), override_mismatch=bool(ocr))
    assign_chunk_ids(pid, pt.top_walk, pt.tree)
    paths = section_paths(pt.top_walk, pt.tree)

    chunks, own_counts = [], {}
    for n in nodes:
        lines, pages = node_lines(n)
        if not lines:
            own_counts[id(n)] = 0
            continue
        ctype, header_n = classify(n, lines)
        blocks, _ = make_blocks(lines, strict=(ctype != "table"))
        header_words = sum(words(l) for l in lines[:header_n]) if ctype == "table" else 0
        pieces = pack(lines, blocks, ctype != "table", header_words)
        for k, idx in enumerate(pieces, start=1):
            chunks.append(make_chunk(pid, uin, n, paths[id(n)], k, len(pieces), idx, lines, pages,
                                     ctype, header_n, bool(cfg.get("single_letter_repair")), res, corpus_vocab(),
                                     seg=segmentation_resources(), ocr=ocr))
        own_counts[id(n)] = len(pieces)

    return chunks, coverage_report(pid, cfg, pt, res, nodes, chunks, own_counts)


_TABLE_CACHE = []
_VOCAB_CACHE = []


_SEG_CACHE = []


def segmentation_resources():
    """(word counts, dictionary) for search-text segmentation; built once."""
    if not _SEG_CACHE:
        texts = [" ".join(json.loads(l)["text"].split()) for cfg in CONFIG.values()
                 for l in open(cfg["stripped_jsonl"])]
        dictionary, dict_hash = load_dictionary()
        _SEG_CACHE.append((build_word_counts(texts), dictionary))
        _SEG_CACHE.append(dict_hash)
    return _SEG_CACHE[0]


def corpus_vocab():
    """Ordinary words seen in the four wordings (stored stripped text). Used to verify a repair."""
    if not _VOCAB_CACHE:
        texts = []
        for cfg in CONFIG.values():
            for line in open(cfg["stripped_jsonl"]):
                texts.append(" ".join(json.loads(line)["text"].split()))
        _VOCAB_CACHE.append(build_vocab(texts))
    return _VOCAB_CACHE[0]


def STANDARD_TABLE():
    if not _TABLE_CACHE:
        table, _, _ = build_standard_excl_table()
        _TABLE_CACHE.append(table)
    return _TABLE_CACHE[0]


def coverage_report(pid, cfg, pt, res, nodes, chunks, own_counts):
    """Count every non-empty line of the stripped pages once, by category, from the pages
    themselves. live = headings + chunked + uncovered_real + skipped_by_rule_lines; if
    that identity fails, a line went missing."""
    rows = res.rows
    if cfg.get("exclusion_code_anchor"):  # count the lines the tree actually saw (wrapped headings merged)
        from chunk_anchor import anchor_rows
        rows = anchor_rows(rows, cfg.get("exclusion_code_anchor_minimal", False))
    corrections = cfg.get("heading_corrections", ())
    skip_pages = cfg.get("skip_pages", {})
    total = skipped_page = toc = 0
    for r in rows:
        for line in r["text"].splitlines():
            line = apply_corrections(line.strip(), corrections)
            if not line:
                continue
            total += 1
            if r["page"] in skip_pages:
                skipped_page += 1
            elif TOC_LINE_RE.search(line):
                toc += 1
    live = total - skipped_page - toc

    rules = [(pg, re.compile(rx), why) for pg, rx, why in cfg.get("skip_lines", [])]
    rule_skipped, uncovered_real = [], []
    for page, line in pt.uncovered:
        why = next((w for pg, rx, w in rules if pg == page and rx.match(line)), None)
        (rule_skipped if why else uncovered_real).append((page, line, why))

    headings = (len(nodes) - sum(1 for n in nodes if n.get("heading_in_body"))
                + sum(n.get("extra_heading_lines", 0) for n in nodes))
    chunked = sum(c["n_source_lines"] for c in chunks)
    identity_gap = live - (headings + chunked + len(pt.uncovered))
    non_header = live - headings
    return {
        "policy_id": pid, "total_lines": total, "skipped_page_lines": skipped_page,
        "skip_page_reasons": dict(cfg.get("skip_pages", {})), "toc_lines": toc,
        "live_lines": live, "heading_lines": headings, "chunked_lines": chunked,
        "rule_skipped_lines": rule_skipped, "uncovered_lines": uncovered_real,
        "identity_gap": identity_gap, "non_header_lines": non_header,
        "coverage": (chunked / non_header) if non_header else 1.0,
        "n_chunks": len(chunks), "max_words": max((c["n_words"] for c in chunks), default=0),
        "own_counts": own_counts, "top_walk": pt.top_walk, "tree": pt.tree,
        "extractor": res.extractor, "fallback": res.fallback,
        "pinned_issues": res.pinned_issues, "used_issues": res.used_issues,
    }


# ---------- CIS (customer information sheet) ----------
# The CIS is an IRDAI-mandated template: every insurer uses the same 13 rows in the same order.
# Row titles are matched in order (a printed row number, when present, must agree). The CIS is
# a SUMMARY: source_grade "summary", never ground truth (the wording wins).
CIS_ROWS = [
    (1, "Name of the Insurance Product", r"Name of the Insurance"),
    (2, "Policy Number", r"Policy Number"),
    (3, "Type of Insurance", r"Type of (?:the )?Insurance"),
    (4, "Sum Insured", r"Sum Insured\s*\(?(?:Basis)?"),
    (5, "Policy Coverage", r"Policy Coverage"),
    (6, "Exclusions", r"Exclusions?\b"),
    (7, "Waiting Period", r"Waiting Period"),
    (8, "Financial limits of coverage", r"(?:i\.\s*)?Financial limits"),
    (9, "Claims", r"Claims?\b"),
    (10, "Policy Servicing", r"Policy Servicing"),
    (11, "Grievances / Complaints", r"Grievances?\b"),
    (12, "Things to Remember", r"Things to Remember"),
    (13, "Your Obligations", r"Your Obligations?"),
]
MIN_CIS_ROWS = 8


def find_cis_rows(lines):
    """lines: list of (page, text). Each template row title is searched for independently (the
    text layer of a table does not always keep the template order); the finds are then sorted by
    position. Returns [(row_no, title, line_index)]."""
    found = []
    for num, title, rx in CIS_ROWS:
        pat = re.compile(r"^\s*(?:(\d{1,2})[.)]\s*)?" + rx, re.I)
        for i, (_, text) in enumerate(lines):
            m = pat.match(text)
            if not m:
                continue
            if m.group(1) and int(m.group(1)) != num:
                continue
            if not m.group(1) and len(text.split()) > 8:
                continue  # an un-numbered match must look like a cell title, not a sentence
            found.append((num, title, i))
            break
    found.sort(key=lambda r: r[2])
    return found


def build_cis_chunks(pid):
    """Returns (chunks, report). One chunk (or several, under the size cap) per template row."""
    from extractors import pinned_extractor
    cfg = CONFIG[pid]
    path = ROOT / "data" / "parsed" / "stripped" / f"{pid}_cis.jsonl"
    rows = [json.loads(l) for l in open(path)]
    cis_uin = rows[0]["uin"]
    wording_uin = json.loads(open(cfg["stripped_jsonl"]).readline())["uin"]
    meta = {"doc_type": "cis", "source_grade": "summary", "uin_matches_wording": cis_uin == wording_uin}
    lines = [(r["page"], l.strip()) for r in rows for l in r["text"].splitlines() if l.strip()]
    found = find_cis_rows(lines)
    in_order = [n for n, _, _ in found] == sorted(n for n, _, _ in found)
    # Trust the row boundaries only if the titles appear in template order. If the text layer
    # emits some labels after their content (Care), a "Sum Insured" chunk would hold coverage
    # text, i.e. a wrong label, which is worse than no label.
    structured = len(found) >= MIN_CIS_ROWS and in_order

    # segments: (row_no, title, first_line, last_line_exclusive)
    if structured:
        bounds = [(n, t, i) for n, t, i in found]
        segs = []
        if bounds[0][2] > 0:
            segs.append((0, "Front matter", 0, bounds[0][2]))
        for k, (n, t, i) in enumerate(bounds):
            end = bounds[k + 1][2] if k + 1 < len(bounds) else len(lines)
            segs.append((n, t, i, end))
    else:
        segs = [(0, "Whole document (no row structure found)", 0, len(lines))]

    res = type("R", (), {"extractor": pinned_extractor(pid, "cis"), "fallback": False})()
    chunks = []
    for n, title, a, b in segs:
        seg_lines = [t for _, t in lines[a:b]]
        seg_pages = [pg for pg, _ in lines[a:b]]
        node = {"chunk_id": f"{pid}:cis:row{n}" if structured else f"{pid}:cis:all", "title": title,
                "page": seg_pages[0], "id": f"row{n}" if structured else "all"}
        ctype, header_n = classify(node, seg_lines)
        blocks, _ = make_blocks(seg_lines, strict=(ctype != "table"))
        header_words = sum(words(l) for l in seg_lines[:header_n]) if ctype == "table" else 0
        pieces = pack(seg_lines, blocks, ctype != "table", header_words)
        path_labels = ["CIS", f"row {n}. {title}" if n else title]
        for k, idx in enumerate(pieces, start=1):
            c = make_chunk(pid, cis_uin, node, path_labels, k, len(pieces), idx, seg_lines, seg_pages,
                           ctype, header_n, False, res, set(), meta)
            c["row_no"] = n or None
            c["row_structure"] = "template-rows" if structured else "none"
            chunks.append(c)
    total = len(lines)
    chunked = sum(c["n_source_lines"] for c in chunks)
    rep = {"policy_id": pid, "rows_found": [n for n, _, _ in found], "structured": structured,
           "why_not": None if structured else ("template order not preserved in the text layer"
                                               if len(found) >= MIN_CIS_ROWS else
                                               f"only {len(found)} template row titles found in the text layer"),
           "total_lines": total, "chunked_lines": chunked, "n_chunks": len(chunks),
           "cis_uin": cis_uin, "wording_uin": wording_uin, "uin_matches_wording": meta["uin_matches_wording"],
           "max_words": max(c["n_words"] for c in chunks), "chunks": chunks}
    return chunks, rep


def serialize(chunks):
    return "".join(json.dumps(c, ensure_ascii=False) + "\n" for c in chunks)


def print_counted_tree(pid, rep):
    """Tree with chunks per node ('own') and, for top-level nodes, the subtree total."""
    own = rep["own_counts"]

    def sub_sum(children):
        return sum(own[id(c)] + sub_sum(c["children"]) for c in children)

    def subtotal(top):  # top-level nodes keep their children in tree[number]
        return own[id(top)] + sub_sum(rep["tree"][top["number"]])

    def rec(children, depth):
        for n in children:
            t = n["title"] if len(n["title"]) <= 55 else n["title"][:52] + "..."
            print(f"{'    ' * depth}{n['id']} {t}  (p{n['page']}) [{own[id(n)]}]")
            rec(n["children"], depth + 1)

    print(f"{pid}  ({rep['n_chunks']} chunks)")
    for sec in rep["top_walk"]:
        t = sec["title"] if len(sec["title"]) <= 55 else sec["title"][:52] + "..."
        print(f"  {label(sec) if not isinstance(sec['number'], int) else str(sec['number']) + '. ' + t}"
              f"  (p{sec['page']}) own={own[id(sec)]} subtree={subtotal(sec)}")
        if "--deep" in sys.argv:
            rec(rep["tree"][sec["number"]], 2)


def out_dir_from_argv():
    if "--out" in sys.argv:
        return Path(sys.argv[sys.argv.index("--out") + 1])
    return OUT_DIR


def main():
    out_dir = out_dir_from_argv()
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"{'policy':20} {'chunks':>6} {'lines':>6} {'skipP':>6} {'toc':>4} {'head':>5} "
          f"{'chunked':>7} {'uncov':>5} {'rule':>4} {'gap':>3} {'cover%':>7} {'maxW':>5}")
    reports = {}
    for pid in CONFIG:
        chunks, rep = build_policy_chunks(pid)
        (out_dir / f"{pid}.jsonl").write_text(serialize(chunks), encoding="utf-8")
        reports[pid] = rep
        print(f"{pid:20} {rep['n_chunks']:6} {rep['total_lines']:6} {rep['skipped_page_lines']:6} "
              f"{rep['toc_lines']:4} {rep['heading_lines']:5} {rep['chunked_lines']:7} "
              f"{len(rep['uncovered_lines']):5} {len(rep['rule_skipped_lines']):4} "
              f"{rep['identity_gap']:3} {rep['coverage'] * 100:6.2f}% {rep['max_words']:5}")
    print(f"\n{'CIS':20} {'chunks':>6} {'lines':>6} {'chunked':>7} {'rows found':<34} {'cis uin = wording uin':>22} {'maxW':>5}")
    for pid in CONFIG:
        cchunks, crep = build_cis_chunks(pid)
        (out_dir / f"{pid}_cis.jsonl").write_text(serialize(cchunks), encoding="utf-8")
        found = crep["rows_found"] if crep["structured"] else "none (whole-doc fallback)"
        print(f"{pid:20} {crep['n_chunks']:6} {crep['total_lines']:6} {crep['chunked_lines']:7} "
              f"{str(found):<34} {str(crep['uin_matches_wording']):>22} {crep['max_words']:5}")
    for pid in CONFIG:
        _, crep = build_cis_chunks(pid)
        if not crep["structured"]:
            print(f"  [CIS no rows]     {pid}: {crep['why_not']} (found {crep['rows_found']})")
    print()
    for pid, rep in reports.items():
        for pg, line, why in rep["rule_skipped_lines"]:
            print(f"  [skipped by rule] {pid} p{pg}: {line!r} -- {why}")
        for pg, why in rep["skip_page_reasons"].items():
            print(f"  [skipped page]    {pid} p{pg}: {rep['skipped_page_lines']} lines -- {why}")
        for pg, line, _ in rep["uncovered_lines"]:
            print(f"  [UNCOVERED]       {pid} p{pg}: {line!r}")
        if rep["fallback"]:
            print(f"  [EXTRACTOR FALLBACK] {pid}: pinned extractor failed the guard ({rep['pinned_issues']}); "
                  f"used {rep['extractor']} instead")
        elif rep["used_issues"]:
            print(f"  [GUARD WARNING]   {pid}: {rep['used_issues']} (no better extractor found)")
    segmentation_resources()
    import pdfplumber, pypdf
    info = {"pypdf": pypdf.__version__, "pdfplumber": pdfplumber.__version__,
            "segmentation_dictionary": "/usr/share/dict/words" if _SEG_CACHE[1] else None,
            "segmentation_dictionary_sha256_16": _SEG_CACHE[1]}
    (out_dir / "_build_info.json").write_text(json.dumps(info, indent=1) + "\n")
    print()
    for pid, rep in reports.items():
        print_counted_tree(pid, rep)
        print()


if __name__ == "__main__":
    main()
