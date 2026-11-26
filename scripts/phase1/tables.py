"""Rules v2 (F3): tables as table chunks, and their cell text out of the prose.

A text extractor (pypdf) reads a table as a stream of unrelated lines: cells of different rows glued together, a header far from its
values. pdfplumber can see the ruling lines, so it knows the rows and columns. This module:

1. extract_tables(pdf): every table pdfplumber finds, as a clean grid (page, bbox, rows of cell text). A "table" is kept only if it is a DATA
   table: at least 2 rows and 2 columns after empty ones are dropped, and not a LAYOUT table. Layout tables are the page-wide boxes some
   wordings use to print a clause next to its plain-language explanation: their cells hold clause headings ("D.1.9 ... (Code- Excl09)",
   "E.1.3. Renewal ...") or long prose, and they stay in the prose stream so the clause tree can see them.
2. table_lines(table): the grid as row-wise text. With a header row each row is "Header: value | Header: value"; without one, "value | value".
   A table with no header of its own (a continuation on the next page) inherits the previous table's header when the column counts match.
3. apply_tables(rows, tables): returns stripped page rows in which each accepted table's cell lines are removed from the prose and replaced
   by one block: a marker line "[[TABLE n]]" followed by n row lines. chunk_section_tree turns that block into a table node. A prose line is
   treated as table text when its letters-and-digits are a substring of the table's cell text; a very short line only when its
   neighbour line was. Table text the extractor split differently stays in the prose (reported as `left_in_prose`).

Rules v3 (F7), still generic:
   - a table that starts at the top of the page right after a table that ended at the bottom of the previous page, with the same column
     count, is a CONTINUATION: it uses the earlier header (its first row is data, or a repeat of the header and is dropped) and is merged into
     the earlier table's chunk (marker "[[TABLE n cont]]"); pages are kept per row.
   - cells that pdfplumber reports as merged with the cell above (None, not an empty string) take the value above ("Consultation" spanning two rows).
   - a prose line matches table text after the unmapped-glyph artefact "Pulmona/r_y" (pypdf) is repaired, so those lines no longer stay behind as prose.
   - a page where the ruling-lines strategy finds no table is tried again with the text-position strategy, and the result is kept only if it
     looks like a table (see _text_table_ok): rows of short cells in aligned columns.

Nothing here knows any insurer. It is switched on per policy with cfg["tables"] (the generic driver sets it; the four build policies do not).
"""
import re

from glyphs import fold_ligatures

MARKER_RE = re.compile(r"^\[\[TABLE (\d+)( cont)?\]\]$")
CLAUSE_CELL_RE = re.compile(r"^(?:[A-Z](?:\.\s?\d{1,2}){1,4}|\d{1,2}(?:\.\d{1,2}){1,3})\.?\s+\S")
CODE_RE = re.compile(r"Code\s*[-–—]?\s*Ex[ce]l", re.I)
MIN_SHORT = 6          # a line with fewer letters/digits than this is table text only next to a line that is
LAYOUT_LONG_CELL = 250  # median non-empty cell longer than this: prose in a box, not data
HEADER_MAX = 40        # a first row with a longer cell is data (a two-column list of names), not a header

REPORT = {}  # pdf path -> {"found": n, "layout": n, "tiny": n}


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", _repair_glyphs(fold_ligatures(s)).lower())


GLYPH_ARTEFACT_RE = re.compile(r"/([a-z]{1,3}(?:_[a-z]{1,3})*)(?![A-Za-z0-9/])")  # "Pulmona/r_y", "Gra/ft": unmapped ligature glyph names


def _repair_glyphs(s):
    return GLYPH_ARTEFACT_RE.sub(lambda m: m.group(1).replace("_", ""), s) if "/" in s else s


def _clean(cell):
    return re.sub(r"\s+", " ", fold_ligatures(cell or "")).strip()


def is_layout(grid):
    """True for a page-layout box (clause beside its explanation) rather than a data table."""
    cells = [c for row in grid for c in row if c]
    if not cells:
        return True
    first = [row[0] for row in grid if row and row[0]]
    clause_rows = sum(bool(CLAUSE_CELL_RE.match(c)) for c in first)
    if first and clause_rows / len(first) >= 0.4:
        return True
    if any(CODE_RE.search(c) for c in cells):
        return True
    lens = sorted(len(c) for c in cells)
    return lens[len(lens) // 2] > LAYOUT_LONG_CELL


def _grid(raw, carry=None, want_last=False):
    """Clean grid. A cell pdfplumber reports as None is merged with the cell above it (a "Consultation" cell spanning two rows) and takes
    its value; carry = the last row of the previous page's table, for a merged cell in this table's first row."""
    rows, last = [], list(carry or [])
    for i, r in enumerate(raw):
        row = []
        for j, c in enumerate(r):
            v = _clean(c)
            # the first row of a continuation page starts under the previous page's merged cells, which are blank there, not None
            if (c is None or (i == 0 and carry and not v)) and any(r[j + 1:]) and j < len(last):  # content to its right: merged, not a banner
                v = last[j]  # merged cell: same value as above
            row.append(v)
        if any(row):
            rows.append(row)
            last = row
    rows = [r for r in rows if any(r)]
    keep = [j for j in range(max((len(r) for r in rows), default=0)) if any(j < len(r) and r[j] for r in rows)]
    grid = [[r[j] if j < len(r) else "" for j in keep] for r in rows]
    return (grid, rows[-1] if rows else None) if want_last else grid


TEXT_STRATEGY = {"vertical_strategy": "text", "horizontal_strategy": "text"}


def _text_table_ok(grid):
    """A table found by text positions (no ruling lines) is kept only if it is clearly tabular: 4+ rows, 2 to 8 columns, short cells,
    most rows filled in more than one column, and few sentences (a justified paragraph also splits into 'columns')."""
    cells = [c for r in grid for c in r if c]
    if len(grid) < 4 or not 2 <= len(grid[0]) <= 8 or not cells:
        return False
    lens = sorted(len(c) for c in cells)
    multi = sum(sum(bool(c) for c in r) >= 2 for r in grid) / len(grid)
    sentences = sum(c.endswith(".") and len(c) > 40 for c in cells) / len(cells)
    return lens[len(lens) // 2] <= 60 and multi >= 0.8 and sentences < 0.2


def _words_cross_columns(page, t, limit=0.02):
    """True if more than `limit` of the words in the table cut across one of its column boundaries. A real table has gutters that no word
    crosses; a justified paragraph split into 'columns' by the text strategy cuts through words ("Lombard G" | "eneral")."""
    xs = sorted({round(c[0], 1) for c in t.cells} - {round(t.bbox[0], 1)})
    words = [w for w in page.extract_words() if t.bbox[1] - 1 <= w["top"] and w["bottom"] <= t.bbox[3] + 1]
    if not words or not xs:
        return True
    crossing = sum(any(w["x0"] + 0.5 < x < w["x1"] - 0.5 for x in xs) for w in words)
    return crossing / len(words) > limit


def _header_of(grid, titles_ok=True):
    """(header, titles, grid) for a table that starts here: leading one-cell rows are titles, a first row of short non-numeric cells is the header."""
    titles = []
    while titles_ok and len(grid) > 2 and sum(bool(c) for c in grid[0]) == 1 and grid[0][0]:  # a one-cell row above the header is a table title
        titles.append(grid[0][0])
        grid = grid[1:]
    first = grid[0]
    short = all(len(c) <= HEADER_MAX for c in first)
    # a header has two named columns, or one when a title sits above it and the other header cells are lost from the text layer
    named = sum(bool(c) for c in first)
    if short and (named >= 2 or (titles and named == 1 and len(first) >= 3)) \
            and not any(re.fullmatch(r"[\d,.\s%₹]+", c) for c in first if c):
        return first, titles, grid[1:]
    return None, titles, grid


def extract_tables(pdf_path):
    """{page: [ {"page", "bbox", "grid", "header", "titles", "continues"} ]} for every data table on every page. Cached per file."""
    key = str(pdf_path)
    if key in _CACHE:
        return _CACHE[key]
    import pdfplumber
    out, rep = {}, {"found": 0, "layout": 0, "tiny": 0, "continued": 0, "text_strategy": 0}
    prev, prev_h = None, None
    with pdfplumber.open(key) as doc:
        for pno, page in enumerate(doc.pages, 1):
            found = sorted(page.find_tables(), key=lambda t: (t.bbox[1], t.bbox[0]))
            from_text = False
            if not found:  # no ruling lines: try the text positions, keep it only if it is clearly a table
                cand = [t for t in page.find_tables(TEXT_STRATEGY) if _text_table_ok(_grid(t.extract())) and not _words_cross_columns(page, t)]
                if cand:
                    found, from_text = sorted(cand, key=lambda t: (t.bbox[1], t.bbox[0])), True
            for t in found:
                rep["found"] += 1
                top_of_page = t.bbox[1] <= 0.15 * page.height
                continues = bool(prev and prev["page"] == pno - 1 and top_of_page and prev["bbox"][3] >= 0.75 * prev_h)
                grid, last_raw = _grid(t.extract(), carry=prev.get("last_raw") if continues else None, want_last=True)
                if len(grid) < 2 or len(grid[0]) < 2:
                    rep["tiny"] += 1
                    continue
                if is_layout(grid):
                    rep["layout"] += 1
                    continue
                if continues and sum(bool(c) for c in grid[0]) == 1:
                    continues = False  # a one-cell first row is the title of a NEW table, not rows of the one above
                if continues and len(grid[0]) == len(prev["grid"][0]):
                    header, titles = prev["header"], []
                    if header and [c.lower() for c in grid[0]] == [c.lower() for c in header]:
                        grid = grid[1:]  # the page repeats the header row
                    rep["continued"] += 1
                else:
                    continues = False
                    header, titles, grid = _header_of(grid)
                    if header is None and prev and prev["header"] and len(prev["header"]) == len(grid[0]) and pno - prev["page"] <= 1:
                        header = prev["header"]  # no header of its own: the previous table's
                if not grid:
                    continue
                rep["text_strategy"] += from_text
                tab = {"page": pno, "bbox": [round(x, 1) for x in t.bbox], "grid": grid, "header": header, "titles": titles,
                       "continues": continues, "last_raw": last_raw}
                out.setdefault(pno, []).append(tab)
                prev, prev_h = tab, page.height
    REPORT[key] = rep
    _CACHE[key] = out
    return out


_CACHE = {}


def table_lines(tab):
    """One line per data row: 'Header: value | Header: value' (empty cells skipped), or 'value | value' with no header."""
    head = tab["header"]
    lines = [" - ".join(tab.get("titles", []))] if tab.get("titles") else []
    for row in tab["grid"]:
        if head:
            parts = [f"{h}: {v}" if h else v for h, v in zip(head, row) if v]
        else:
            parts = [v for v in row if v]
        if parts:
            lines.append(" | ".join(parts))
    return lines


def apply_tables(rows, tables_by_page):
    """Page rows with each page's accepted tables replaced by marker + row lines (see the module docstring). Returns (rows, stats)."""
    stats = {"tables": 0, "table_rows": 0, "prose_lines_removed": 0, "tables_without_prose_match": 0, "removed": {}}
    out = []
    for r in rows:
        tabs = tables_by_page.get(r["page"])
        if not tabs:
            out.append(r)
            continue
        lines = r["text"].splitlines()
        texts = [_norm(" ".join([c for c in t.get("titles", [])] + [c for row in ([t["header"]] if t["header"] else []) + t["grid"] for c in row if c]))
                 for t in tabs]
        owner = [None] * len(lines)
        for i, line in enumerate(lines):
            n = _norm(line)
            if len(n) >= MIN_SHORT:
                owner[i] = next((k for k, T in enumerate(texts) if n in T), None)
        for _ in range(2):  # short lines ("Yes", "12") join the table only beside a line that is already table text
            for i, line in enumerate(lines):
                n = _norm(line)
                if owner[i] is None and n and len(n) < MIN_SHORT:
                    for j in (i - 1, i + 1):
                        if 0 <= j < len(lines) and owner[j] is not None and n in texts[owner[j]]:
                            owner[i] = owner[j]
                            break
        new, placed = [], set()
        for i, line in enumerate(lines):
            k = owner[i]
            if k is None:
                new.append(line)
                continue
            stats["prose_lines_removed"] += 1
            stats["removed"].setdefault(r["page"], []).append(line)
            if k not in placed:
                placed.add(k)
                tl = table_lines(tabs[k])
                new.append(f"[[TABLE {len(tl)}{' cont' if tabs[k].get('continues') else ''}]]")
                new.extend(tl)
        for k, tab in enumerate(tabs):
            if k not in placed:
                stats["tables_without_prose_match"] += 1
                tl = table_lines(tab)
                new.append(f"[[TABLE {len(tl)}{' cont' if tab.get('continues') else ''}]]")
                new.extend(tl)
        for k, tab in enumerate(tabs):
            stats["tables"] += 1
            stats["table_rows"] += len(table_lines(tab))
        out.append({**r, "text": "\n".join(new)})
    return out, stats
