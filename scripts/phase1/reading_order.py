"""F9 (rules v4): reading order from word positions, opt-in per policy.

Some PDFs print a block before the heading it belongs under (the content stream is not in reading order). For a policy listed in
OPT_IN, extract_pages re-orders the LINES of a page from their positions. Only the order changes: every line of pypdf's own text is
kept as it is, so the words of a page are the same multiset before and after (asserted).

Method, per page:
  1. pypdf prints the page with a visitor that records each text fragment's position; lines of the page text are aligned to the
     fragments by their non-space characters (a page where the alignment fails is left alone and logged).
  2. every line gets a box from pdfplumber words on the same baseline (starting at the word nearest to the line's start point).
  3. lines inside a ruled table (pdfplumber find_tables) form one block that keeps its stream order.
  4. recursive XY-cut through blank bands: a vertical band (>= MIN_V_GAP) splits columns first, else a horizontal band
     (>= MIN_H_GAP) splits rows; blocks are read top-to-bottom, left-to-right. No fixed x or y.
  5. the position order is used only if it differs materially from the stream order: at least MIN_MOVED lines AND MIN_FRAC of
     the lines sit outside the longest run that is already in the same relative order.
"""
import re
from bisect import bisect_left

OPT_IN = set()          # policy ids; empty = nothing is reordered (the four build policies)
LOG = {}                # policy id -> {"reordered": [pages], "skipped": {page: reason}}
MIN_V_GAP = 5.0
MIN_H_GAP = 4.0
MIN_MOVED = 3
MIN_FRAC = 0.10
MAX_TABLE_AREA = 0.5   # share of the page


def _nonspace(s):
    return re.sub(r"\s+", "", s)


def fragments(page):
    """(page text, [(fragment text, x, y)]) from one pypdf extraction with a visitor."""
    frs = []

    def vis(text, cm, tm, fd, fs):
        if text and text.strip():
            x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4]
            y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
            frs.append((text, x, y))

    return page.extract_text(visitor_text=vis), frs


def line_anchors(text, frs):
    """For each line of `text`, the (x, y) of the fragment holding its first non-space character; None if the alignment fails."""
    flat = []
    for k, (t, _, _) in enumerate(frs):
        flat += [k] * len(_nonspace(t))
    lines = text.split("\n")
    if "".join(_nonspace(f[0]) for f in frs) != _nonspace(text):
        return lines, None
    out, pos = [], 0
    for l in lines:
        n = len(_nonspace(l))
        if n == 0:
            out.append(None)
            continue
        k = flat[pos]
        out.append((frs[k][1], frs[k][2]))
        pos += n
    return lines, out


def boxes_for(lines, anchors, plumber_page):
    """Box (x0, top, x1, bottom) per line (None for blank lines), or None if too many lines cannot be placed."""
    words = plumber_page.extract_words()
    h = float(plumber_page.height)
    boxes, bad = [], 0
    for l, a in zip(lines, anchors):
        if a is None:
            boxes.append(None)
            continue
        x, y = a
        base = h - y
        near = [w for w in words if abs(w["bottom"] - base) < 6 and w["x1"] > x - 2]
        if not near:
            boxes.append("bad"); bad += 1; continue
        dmin = min(abs(w["bottom"] - base) for w in near)
        cand = [w for w in near if abs(w["bottom"] - base) <= dmin + 1.5]
        first = min(cand, key=lambda w: w["x0"] if w["x0"] >= x - 2 else 1e9 + w["x0"])
        need = len(re.sub(r"[^A-Za-z0-9]", "", l)) or 1
        run = sorted((w for w in words if abs(w["bottom"] - first["bottom"]) < 2.5 and w["x0"] >= first["x0"] - 1),
                     key=lambda w: w["x0"])
        got, used = 0, []
        for w in run:
            used.append(w)
            got += len(re.sub(r"[^A-Za-z0-9]", "", w["text"]))
            if got >= need * 0.9:
                break
        boxes.append((min(w["x0"] for w in used), min(w["top"] for w in used), max(w["x1"] for w in used), max(w["bottom"] for w in used)))
    if bad > 0.1 * max(1, sum(1 for b in boxes if b is not None)):
        return None
    return [None if b == "bad" else b for b in boxes]


def _union(bs):
    return (min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs))


def _gap(items, lo, hi):
    """Largest blank band along axis (lo,hi = indexes of the box edges) and the index where the cut falls (items sorted by lo)."""
    srt = sorted(items, key=lambda it: it[0][lo])
    best, at, reach = 0.0, None, srt[0][0][hi]
    for k in range(1, len(srt)):
        g = srt[k][0][lo] - reach
        if g > best:
            best, at = g, k
        reach = max(reach, srt[k][0][hi])
    return best, at, srt


def xy_cut(items):
    """items: [(box, id)] -> ids in reading order."""
    if len(items) <= 1:
        return [i for _, i in items]
    gv, kv, sv = _gap(items, 0, 2)
    if kv is not None and gv >= MIN_V_GAP:
        return xy_cut(sv[:kv]) + xy_cut(sv[kv:])
    gh, kh, sh = _gap(items, 1, 3)
    if kh is not None and gh >= MIN_H_GAP:
        return xy_cut(sh[:kh]) + xy_cut(sh[kh:])
    return [i for _, i in sorted(items, key=lambda it: (round(it[0][1]), it[0][0]))]


def moved(order):
    """Number of lines outside the longest increasing run of `order` (stream indexes in position order)."""
    tails = []
    for v in order:
        k = bisect_left(tails, v)
        if k == len(tails):
            tails.append(v)
        else:
            tails[k] = v
    return len(order) - len(tails)


def reorder_lines(lines, boxes, table_boxes=()):
    """New line order (list of indexes), or None when the position order is not materially different."""
    atoms, by_atom = [], {}
    for i, b in enumerate(boxes):
        if b is None:
            continue
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        t = next((k for k, tb in enumerate(table_boxes) if tb[0] - 1 <= cx <= tb[2] + 1 and tb[1] - 1 <= cy <= tb[3] + 1), None)
        if t is None:
            atoms.append((b, ("l", i)))
        else:
            by_atom.setdefault(t, []).append(i)
    for t, idx in by_atom.items():
        atoms.append((table_boxes[t], ("t", t)))
    ordered = xy_cut(atoms)
    pos_order = []
    for kind, v in ordered:
        pos_order += [v] if kind == "l" else by_atom[v]
    first = {i: n for n, i in enumerate(sorted(pos_order))}
    seq = [first[i] for i in pos_order]
    n = len(seq)
    m = moved(seq)
    if m < MIN_MOVED or m < MIN_FRAC * n:
        return None
    return pos_order


def reorder_page(page, plumber_page):
    """(new page text, reason). reason is 'reordered', 'same' or a skip reason; text is unchanged unless 'reordered'."""
    text, frs = fragments(page)
    if not text.strip():
        return text, "empty"
    lines, anchors = line_anchors(text, frs)
    if anchors is None:
        return text, "skipped: fragments do not align with the page text"
    boxes = boxes_for(lines, anchors, plumber_page)
    if boxes is None:
        return text, "skipped: lines not located on the page"
    area = float(plumber_page.width) * float(plumber_page.height)
    # a "table" covering most of the page is a layout frame (columns drawn as cells), not a data table: its lines are ordered like the rest
    tb = [t.bbox for t in plumber_page.find_tables()
          if (t.bbox[2] - t.bbox[0]) * (t.bbox[3] - t.bbox[1]) < MAX_TABLE_AREA * area]
    order = reorder_lines(lines, boxes, tb)
    if order is None:
        return text, "same"
    # a text line that could not be placed follows the line before it in the stream; blank lines are dropped
    after, placed = {}, set(order)
    for i, l in enumerate(lines):
        if i not in placed and l.strip():
            j = i - 1
            while j >= 0 and j not in placed and not (j in after):
                j -= 1
            after.setdefault(j, []).append(i)
    seq = [i for k in ([-1] if -1 in after else []) for i in after[-1]]
    for i in order:
        seq.append(i)
        seq += after.get(i, [])
    new = "\n".join(lines[i] for i in seq)
    assert sorted(re.findall(r"\S+", new)) == sorted(re.findall(r"\S+", text)), "reordering changed the words of the page"
    return new, "reordered"


def reorder_document(path, pages, pid):
    """pages (stream order) -> pages with position order applied where it differs materially; logs per policy."""
    import pdfplumber
    from pypdf import PdfReader
    reader = PdfReader(str(path))
    log = LOG.setdefault(pid, {"reordered": [], "skipped": {}})
    out = []
    with pdfplumber.open(str(path)) as doc:
        for i, (pg, base) in enumerate(zip(doc.pages, pages), 1):
            try:
                new, why = reorder_page(reader.pages[i - 1], pg)
            except AssertionError:
                raise
            except Exception as e:
                new, why = base, f"skipped: {type(e).__name__}"
            if why == "reordered" and sorted(l for l in new.split("\n") if l.strip()) != sorted(l for l in base.split("\n") if l.strip()):
                new, why = base, "skipped: page text differs from the stream text"
            if why == "reordered":
                log["reordered"].append(i)
                out.append(new)
            else:
                if why.startswith("skipped"):
                    log["skipped"][i] = why
                out.append(base)
    return out
