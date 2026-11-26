#!/usr/bin/env python3
"""Phase 1, step 6, first pass: detect and print the section tree for each of the
four wording documents. This only finds headings and builds the tree -- it does
NOT assemble chunk text yet. Stop here for the owner to confirm before the full
chunker (which also handles waiting-period/sub-limit tables, stub-merging, and
chunk metadata) gets written.

Why a bare "starts with a number" regex isn't enough: it matches real headings
("1. Preamble") and ordinary numbered list items inside a clause ("1.
Obesity-related cardiomyopathy", one line of a symptom list) equally well. Real
top-level sections appear exactly once each, strictly increasing, start to
finish; list items restart from 1 repeatedly elsewhere. A candidate only
becomes a confirmed top-level heading if its number is exactly the next
expected one AND it scores high enough on heading-likeness (bold font, short,
capitalised, not colon/period-terminated unless bold forgives the period --
this last part matters: Aspire's real section 4 is "Benefits available under
the policy." with a genuine trailing period, which an earlier hard reject-on-
trailing-period rule threw away).

"(Code- ExclNN)" is treated as a generic signal, not a per-insurer pattern,
because it's the one marker that's actually consistent across insurers.
Lines carrying it are never top-level candidates and are always attached as a
child of whichever Exclusions-related node is currently active -- this
matters because Care Classic's exclusion categories are numbered "5." through
"15.", continuing the outer sequence instead of nesting as "4.1, 4.2..."; left
unhandled, that reads as 11 fake top-level sections and strands the walk
before it reaches the real section 5 ("General Terms and Clauses").

Dotted sub-clauses ("3.1.1 Accident") only need two checks: the parent
top-level section must be active, and a capitalised title must follow --
this is what stops "1.5 times the Sum Insured" in running text from being
mistaken for a sub-clause "1.5". Tata doesn't use dotted numbering at all; its
definitions are grouped under roman-numeral markers ("i. Standard
Definitions" / "ii. Specific Definitions"), confirmed by reading the source
PDF -- both groups restart their own flat 1..N numbering, which is why a bare
"1. Accident" and an unrelated "1. Age" both exist. The group is folded into
the clause id (e.g. "1.ii.1") specifically so the two don't collide.

Run from the project folder:  python scripts/phase1/chunk_section_tree.py
"""
import json
import re
import unicodedata
from typing import NamedTuple

import pdfplumber

from glyphs import fold_ligatures
from chunk_config import CONFIG, GENERIC_EXCL_CODE_RE, GENERIC_ANNEXURE_RE, GENERIC_LETTERED_SUB_RE, GENERIC_DEFINITION_ITEM_RE

TOC_LINE_RE = re.compile(r"\.{3,}\s*\d+\s*$|\s{4,}\d{1,3}\s*$")
EXCL_CODE_RE = re.compile(GENERIC_EXCL_CODE_RE)
ANNEXURE_RE = re.compile(GENERIC_ANNEXURE_RE)
LETTERED_SUB_RE = re.compile(GENERIC_LETTERED_SUB_RE)
DEFINITION_ITEM_RE = re.compile(GENERIC_DEFINITION_ITEM_RE)
TABLE_MARK_RE = re.compile(r"^\[\[TABLE (\d+)( cont)?\]\]$")  # written by tables.apply_tables
DEF_SCOPE_RE = re.compile(r"definition|defined terms", re.I)  # same words as chunk_titles.DEF_SECTION_RE
PART_TOP_PREFIX = r"^([a-z])\."   # marks the lowercase-lettered "a. PREAMBLE:" part pattern (see chunk_config, rules v3)
LETTER_TOP_PREFIX = r"^Section\s+([A-Z])\s"   # marks the lettered form of the "Section" pattern (see chunk_config)
SCORE_THRESHOLD = 3
# A keyword heading ("Section N - Title", "Article N", "Clause N") with the next expected number is strong
# evidence without boldness, and boldness cannot always be read: on an OCR'd PDF the file's own text layer
# (where the font is looked up) can disagree with the text we OCR'd. A bare "N." needs bold to be trusted.
KEYWORD_SCORE_THRESHOLD = 2


def apply_corrections(line, corrections):
    """A handful of confirmed, narrow text-level fixes for specific documents
    (e.g. Tata's "Section 5" being misrendered as "Section s" -- confirmed by
    reading the content that follows it). Applied before any pattern matching
    so every downstream check (bold lookup, exact-line comparisons) sees the
    corrected text consistently."""
    for find, replace in corrections:
        line = re.sub(find, replace, line)
    return line


def score_heading(title, is_bold):
    title = title.strip()
    score = 0
    if is_bold:
        score += 2
    if len(title) <= 55:
        score += 1
    if title[:1].isupper():
        score += 1
    if title.endswith(":"):
        score -= 1
    if title.endswith(".") and not is_bold:
        score -= 1
    return score


def _norm_chars(s):
    # the same fold on both sides: the PDF's own words still hold the glyph "ﬁ", the stripped line already reads "fi"
    return re.sub(r"[^a-z0-9]", "", fold_ligatures(s).lower())


class BoldChecker:
    """Targeted character-level bold check: finds the matched line's text
    (normalised to a bare alphanumeric stream) inside the same normalised stream
    of a specific PDF page's words, and reports whether the words spanning that
    range are bold. Matching at the character level (not word-by-word) matters
    because pdfplumber and pypdf tokenise differently -- pdfplumber merges
    "- Definitions" into a single word "-Definitions" where the stripped text
    (from pypdf) has it as two separate tokens "-" "Definitions"; an exact
    token-sequence match would miss this and never confirm boldness at all."""

    def __init__(self, pdf_path):
        self._pdf = pdfplumber.open(str(pdf_path))
        self._word_cache = {}

    def close(self):
        self._pdf.close()

    def _words(self, page_num):
        if page_num not in self._word_cache:
            page = self._pdf.pages[page_num - 1]
            self._word_cache[page_num] = page.extract_words(extra_attrs=["fontname"])
        return self._word_cache[page_num]

    def is_bold(self, page_num, raw_line, lookahead_chars=40):
        needle = _norm_chars(raw_line)[:lookahead_chars]
        if not needle or page_num > len(self._pdf.pages):
            return None
        words = self._words(page_num)
        # build the normalised stream plus, for each char, which word index produced it
        stream, owner = [], []
        for wi, w in enumerate(words):
            for ch in _norm_chars(w["text"]):
                stream.append(ch)
                owner.append(wi)
        stream = "".join(stream)
        idx = stream.find(needle)
        if idx == -1:
            return None  # not found on this page -- can't confirm either way
        span_word_idxs = sorted(set(owner[idx:idx + len(needle)]))
        fonts = [words[i]["fontname"] for i in span_word_idxs]
        return any("bold" in f.lower() for f in fonts)


def pick_best_top_walk(rows, patterns, known_gaps, bold, corrections=()):
    """Try every generic top-level pattern IN ORDER and take the first one that
    produces a plausible walk (>=2 sections). Patterns are ordered keyword-first
    ("Section N", "Article N", "Clause N") before the bare "N." pattern -- a
    structural keyword is a much less ambiguous signal than a bare number, which
    can also match a long sequential, bold, capitalised list of definitions (as
    it does in Tata's document) and "win" on length alone if length were the
    criterion. Falls back to whichever pattern scored longest only if none hit
    the plausibility bar."""
    best_pattern, best_walk = None, []
    for pattern in patterns:
        keyword_pattern = pattern.startswith((r"^Section", r"^Article", r"^Clause"))
        lettered = pattern.startswith(LETTER_TOP_PREFIX[:-2])
        parts = pattern.startswith(PART_TOP_PREFIX)
        candidates = []
        for row in rows:
            for raw_line in row["text"].splitlines():
                original = raw_line.strip()
                corrected = apply_corrections(original, corrections)
                if not corrected or TOC_LINE_RE.search(corrected) or EXCL_CODE_RE.search(corrected):
                    continue
                m = re.match(pattern, corrected)
                if m:
                    key = ord(m.group(1)) - ord("A") + 1 if lettered else ord(m.group(1)) - ord("a") + 1 if parts else int(m.group(1))
                    candidates.append((key, m.group(2).strip(), row["page"], corrected, original))

        if lettered or parts:
            walk = part_walk(candidates, bold) if parts else lettered_walk(candidates, bold)
            if len(walk) >= 2:
                return pattern, walk
            if len(walk) > len(best_walk):
                best_pattern, best_walk = pattern, walk
            continue
        walk = []
        expected = 1
        for num, title, page, raw, original in candidates:
            while expected in known_gaps:
                expected += 1
            if num != expected:
                continue
            # bold-check against the ORIGINAL text -- a text-level correction (e.g.
            # Tata's "Section s" -> "Section 5") fixes what pypdf extracted, but the
            # underlying PDF glyph is unchanged, so pdfplumber's own character stream
            # still reads "s" at that position too; searching for the corrected text
            # would never find a match and silently lose the bold confirmation.
            is_bold = bold.is_bold(page, original)
            if score_heading(title, bool(is_bold)) < (KEYWORD_SCORE_THRESHOLD if keyword_pattern else SCORE_THRESHOLD):
                continue
            title = title.rstrip(".")  # e.g. Aspire's "Benefits available under the policy."
            walk.append({"number": num, "title": title, "page": page, "bold": is_bold, "raw": raw})
            expected = num + 1
        if len(walk) >= 2:
            return pattern, walk  # first plausible, keyword-ordered pattern wins
        if len(walk) > len(best_walk):
            best_pattern, best_walk = pattern, walk
    return best_pattern, best_walk


def lettered_walk(candidates, bold):
    """Lettered sections ("Section A. Preamble" ... "Section E. ..."). The first occurrence of each letter
    counts, and the letters must run A, B, C ... without a gap. They are NOT required to arrive in order: a text
    layer can print a page's section banner out of order ("Section B" before "Section A" on one page), and that is
    still the same document. Walk entries are sorted by page, then letter; their id is "Section X"."""
    first = {}
    for key, title, page, corrected, original in candidates:
        if key in first:
            continue
        if score_heading(title, bool(bold.is_bold(page, original))) < KEYWORD_SCORE_THRESHOLD:
            continue
        first[key] = {"number": f"Section {chr(ord('A') + key - 1)}", "title": title.rstrip("."), "page": page,
                      "bold": bold.is_bold(page, original), "raw": corrected, "letter_order": key}
    keys = []
    while len(keys) + 1 in first:  # the run A, B, C ... stops at the first missing letter
        keys.append(len(keys) + 1)
    return sorted((first[k] for k in keys), key=lambda e: (e["page"], e["letter_order"]))


def part_walk(candidates, bold):
    """Lowercase-lettered parts ("a. PREAMBLE:", "b. DEFINITIONS:", "d. BENEFITS ..."), rules v3. Unlike the uppercase
    sections, the letters can skip one (a document may go b -> d) and start over (the second half of a policy
    runs "a. EXCLUSIONS", "b. GENERAL TERMS" again): a label counts when its letter is later in the alphabet than
    the previous one, or is "a" again. The first label must be "a". The id is "Part x", "Part x-2" for the
    second "x", and so on, so it stays unique."""
    walk, prev, seen = [], 0, {}
    for key, title, page, corrected, original in candidates:
        if key != 1 and (not walk or key <= prev):
            continue
        if key == 1 and prev == 1 and walk and walk[-1]["page"] == page:
            continue
        if score_heading(title, bool(bold.is_bold(page, original))) < KEYWORD_SCORE_THRESHOLD:
            continue
        letter = chr(ord("a") + key - 1)
        seen[letter] = seen.get(letter, 0) + 1
        number = f"Part {letter}" + (f"-{seen[letter]}" if seen[letter] > 1 else "")
        walk.append({"number": number, "title": title.rstrip(":. "), "page": page,
                     "bold": bold.is_bold(page, original), "raw": corrected})
        prev = key
    return walk


def find_annexures(rows, bold, after_page, corrections=()):
    """Annexures/schedules/appendices aren't part of the sequential N+1 walk --
    they use their own lettering (Tata: "Annexure A") or roman numerals (the
    three Niva/Care documents: "Annexure I/II/III...") and come after the main
    numbered sections. No score/bold threshold is applied here (unlike the main
    walk): checked directly, these annexure headings are NOT bold in any of the
    four documents, and several titles are long sentences rather than short
    phrases -- both would fail the main heading score. The keyword itself
    ("Annexure"/"Schedule N"/"Appendix N" with a letter/roman-numeral/digit
    identifier) is specific enough on its own not to false-positive in running
    prose the way a bare number does, so a plain regex match is the bar."""
    hits = []  # every heading-shaped line, in document order: (page, line number on the page, key, kind, title, line)
    for row in rows:
        if row["page"] < after_page:
            continue
        for li, line in enumerate(row["text"].splitlines()):
            line = apply_corrections(line.strip(), corrections)
            if not line or TOC_LINE_RE.search(line):
                continue
            m = re.match(ANNEXURE_RE, line)
            if m:
                hits.append((row["page"], li, f"{m.group(1)} {m.group(2)}", m.group(3).strip(), line))
    # A list of annexures near the front ("Annexures Summary": Annexure I, II, III, IV on consecutive lines) is a contents
    # list, not the annexures. A hit is "in a list" when a different annexure/appendix key sits within 8 lines of it on the
    # same page; the heading is the first hit of each key that is NOT in a list (the first hit when every hit is).
    def in_list(h):
        return any(o[0] == h[0] and o[2] != h[2] and abs(o[1] - h[1]) <= 8 for o in hits)
    chosen = {}
    for h in hits:
        if h[2] not in chosen or (in_list(chosen[h[2]]) and not in_list(h)):
            chosen[h[2]] = h
    found = []
    for page, li, key, title, line in sorted(chosen.values(), key=lambda h: (h[0], h[1])):
        found.append({"number": key, "title": title or key.split()[0], "page": page,
                      "bold": bold.is_bold(page, line), "raw": line})
    return found


def find_unnumbered_headings(rows, patterns, bold, corrections=(), skip_pages=()):
    """A handful of headings carry no number at all in the source document --
    Tata's "Preamble" has none (unlike the other three insurers, where it's
    "1."). Declared explicitly per policy rather than guessed generically,
    since an un-numbered heading is otherwise indistinguishable from any other
    short capitalised line of body text. Found in document order, before the
    main numbered walk; skip_pages are excluded (Tata's cover page) so this
    can't accidentally match decorative/boilerplate text there."""
    found = []
    for pattern, title in patterns:
        for row in rows:
            if row["page"] in skip_pages:
                continue
            for line in row["text"].splitlines():
                line = apply_corrections(line.strip(), corrections)
                if re.match(pattern, line):
                    is_bold = bold.is_bold(row["page"], line)
                    found.append({"number": title, "title": title, "page": row["page"],
                                  "bold": is_bold, "raw": line})
                    break
            else:
                continue
            break
    return found


def build_subtree(rows, cfg, top_walk):
    """One true linear pass over every line in document order. Switches the
    active top-level section exactly AT its heading line (matched by page +
    exact text), not by a page-range lookup -- two top-level sections can start
    on the same physical page (Tata's "Section 2 - Benefits" and "Section 3 -
    Exclusions" both begin on page 9), and a page-range lookup would wrongly
    hand the tail of section 2's content to section 3. Keeping exclusion-code,
    group, and sub-clause detection in this same pass (rather than separate
    passes per node type) is what lets an exclusion-code line nest under a
    dotted sub-clause like "4.1 Standard Exclusions" when one is active, and
    under the bare top-level section otherwise."""
    for sec in top_walk:
        sec.setdefault("body_lines", [])
    tree = {sec["number"]: [] for sec in top_walk}
    stack_by_top = {}  # top_num -> [(depth, node), ...] currently active, deepest last

    corrections = cfg.get("heading_corrections", ())
    skip_pages = cfg.get("skip_pages", {})
    top_num = None
    walk_pos = {}  # top_num -> how many heading_walk entries have been consumed
    table_counts = {}  # (parent id, page) -> tables so far
    last_table = None  # the table node a "[[TABLE n cont]]" block is merged into
    last_def = {}   # top-level section -> last numbered definition item accepted in it
    last_flat = {}  # scope (group or section id) -> last flat clause number accepted
    next_top_idx = 0
    activated = set()  # indexes into top_walk already switched to (lettered sections may be activated out of list order)
    lettered_tops = {sec["number"] for sec in top_walk if isinstance(sec["number"], str) and sec["number"].startswith("Section ")}
    restore = None  # (top_num, leaf) to go back to at the next page: a lettered banner printed after the page's content
    prev_line = ""
    current_leaf = None  # node (dict) that unmatched body lines get appended to
    uncovered = []  # (page, line) seen before the first top-level heading is found
    skipped = []  # (page, line) on a page explicitly excluded by skip_pages, with its reason
    for row in rows:
        if row["page"] in skip_pages:
            for line in row["text"].splitlines():
                line = line.strip()
                if line:
                    skipped.append((row["page"], line))
            continue
        if restore:  # a banner that moved backwards (see below) only holds the text up to the end of its page
            top_num, current_leaf = restore
            restore = None
        row_lines = iter(row["text"].splitlines())
        for line in row_lines:
            line = apply_corrections(line.strip(), corrections)
            if not line or TOC_LINE_RE.search(line):
                continue

            tm = TABLE_MARK_RE.match(line)
            if tm:  # F3: a table block, n row lines follow. It becomes a child node of whatever is open; prose goes on in the open node
                n_rows = int(tm.group(1))
                body = [next(row_lines).strip() for _ in range(n_rows)]
                if tm.group(2) and last_table is not None:  # F7: the table goes on from the previous page: same chunk, pages kept per row
                    last_table["body_lines"].extend(body)
                    last_table["body_pages"].extend([row["page"]] * len(body))
                    last_table["extra_heading_lines"] = last_table.get("extra_heading_lines", 0) + 1  # this marker line
                    continue
                if top_num is None:
                    uncovered.extend([(row["page"], line)] + [(row["page"], b) for b in body])
                    continue
                stack = stack_by_top.get(top_num, [])
                parent = stack[-1][1] if stack else None
                base = parent["id"] if parent else str(top_num).replace("Section ", "")
                k = table_counts[(base, row["page"])] = table_counts.get((base, row["page"]), 0) + 1
                node = {"id": f"{base}.tbl{row['page']}_{k}", "title": f"Table on page {row['page']}", "page": row["page"],
                        "children": [], "body_lines": body, "body_pages": [row["page"]] * len(body),
                        "table": True}  # the marker line is this node's one "heading" line in the coverage identity
                (parent["children"] if parent else tree[top_num]).append(node)
                last_table = node
                continue

            while next_top_idx in activated:
                next_top_idx += 1
            # the next heading, or (lettered sections only) any not-yet-seen heading on this page: a text layer can
            # print "Section B" and "Section A" of one page in either order
            hit = None
            for ti in range(next_top_idx, len(top_walk)):
                cand = top_walk[ti]
                if cand["page"] != row["page"] and ti > next_top_idx:
                    break
                if ti not in activated and cand["page"] == row["page"] and line == cand["raw"] \
                        and (ti == next_top_idx or cand["number"] in lettered_tops):
                    hit = ti
                    break
            if hit is not None:
                head = top_walk[hit]
                activated.add(hit)
                if head["number"] in lettered_tops and top_num in lettered_tops:
                    if head["number"] == top_num:
                        continue  # already open through one of its own clauses ("B.1" came before the banner "Section B")
                    if head["number"] < top_num:
                        restore = (top_num, current_leaf)  # earlier letter than the open one: keep it for this page only
                top_num = head["number"]
                stack_by_top[top_num] = []
                current_leaf = head
                prev_line = ""
                continue

            lm = LETTERED_SUB_RE.match(line) if lettered_tops else None
            if lm and f"Section {lm.group(1)[0]}" in lettered_tops and lm.group(2)[:1].isupper() \
                    and (top_num is None or top_num != f"Section {lm.group(1)[0]}"):
                # a lettered clause names its own Section: "D.1.9" is in Section D wherever the page order put it
                top_num = f"Section {lm.group(1)[0]}"
                stack_by_top.setdefault(top_num, [])
                restore = None

            if top_num is None:
                uncovered.append((row["page"], line))
                continue

            matched = False
            walk = cfg.get("heading_walk", {}).get(top_num)
            wk = walk_pos.get(top_num, 0)
            if walk and wk < len(walk) and re.match(walk[wk][0], line):
                matched = True
                _, wid, wtitle, depth = walk[wk]
                walk_pos[top_num] = wk + 1
                stack = stack_by_top.setdefault(top_num, [])
                stack[:] = [s_ for s_ in stack if s_[0] < depth]
                parent = stack[-1][1] if stack else None
                node = {"id": f"{parent['id'] if parent else top_num}.{wid}", "title": wtitle,
                        "page": row["page"], "children": [], "body_lines": []}
                (parent["children"] if parent else tree[top_num]).append(node)
                stack.append((depth, node))
                current_leaf = node
            m = None if matched else EXCL_CODE_RE.search(line)
            if m:
                matched = True
                code = m.group(1)
                title = EXCL_CODE_RE.sub("", line).strip()
                title = re.sub(r"^\(?[ivx]{1,4}\)?\.?\s*", "", title, flags=re.IGNORECASE)
                # strip a leading numbering prefix (ReAssure's "6.5.", Care's flat "4.")
                # -- the period is mandatory, not optional: "30-day waiting period" has a
                # digit run with NO following period (just a hyphen into "day"), so it
                # correctly fails this match and keeps its "30"; "4. Change-of-Gender" and
                # "6.5. Rest Cure" both have period+space+capital and correctly get stripped
                m2 = re.match(r"^(\d+(?:\.\d+)*)\.\s+([A-Z0-9].*)$", title)  # digit allowed: "6.3. 30-day waiting period"
                if m2:
                    title = m2.group(2)
                else:  # lettered numbering ("D.1.9. Hazardous sports", "D.1.1 Pre-Existing Diseases"): the trailing period is optional
                    m3 = re.match(r"^[A-Z](?:\.\s?\d{1,2})+\.?\s+([A-Z0-9].*)$", title)
                    if m3:
                        title = m3.group(1)
                title = title.rstrip(":-. ").strip()
                title_quality = "ok"
                # Never build a title from a sentence fragment (the code citation is
                # sometimes on its own line, or trails just the tail of a wrapped
                # sentence) -- fall back to the bare code; a standard-table lookup
                # (built from Care/ReAssure's clean titles) fills in a real title
                # for this where one exists, applied after the whole tree is built.
                # not "< 15 chars" -- that threshold wrongly rejected legitimately short,
                # clean titles like "Breach of law" (13 chars, Care's Excl10)
                if len(title) < 4 or title[:1].islower() or len(title.split()) > 20:
                    title, title_quality = f"Excl{code}", "fallback"
                node = {"id": f"{str(top_num).replace('Section ', '')}.Excl{code}", "title": title, "title_quality": title_quality,
                        "page": row["page"], "children": [], "body_lines": [],
                        "heading_line": line}  # kept: a fallback title drops the sentence it sat on
                stack = stack_by_top.get(top_num, [])
                parent = stack[-1][1]["children"] if stack else tree[top_num]
                parent.append(node)
                current_leaf = node

            if not matched and cfg["group_pattern"]:
                gm = re.match(cfg["group_pattern"], line)
                if gm:
                    matched = True
                    node = {"id": f"{top_num}.{gm.group(1)}", "title": gm.group(2).strip(),
                            "page": row["page"], "children": [], "body_lines": []}
                    tree[top_num].append(node)
                    stack_by_top[top_num] = [(1, node)]
                    current_leaf = node

            if not matched and lettered_tops and top_num in lettered_tops:
                m = LETTERED_SUB_RE.match(line)
                if m and m.group(2)[:1].isupper() and f"Section {m.group(1)[0]}" == top_num:
                    matched = True
                    clause_id = re.sub(r"\s", "", m.group(1))
                    depth = clause_id.count(".") + 1
                    node = {"id": clause_id, "title": m.group(2).strip(), "page": row["page"],
                            "children": [], "body_lines": []}
                    stack = stack_by_top.setdefault(top_num, [])
                    # parent = the open node whose id is a prefix of this one ("D.2.3" is not a child of "D.1" even when
                    # the page printed "D.2" after its clauses)
                    stack[:] = [s_ for s_ in stack if s_[0] < depth and clause_id.startswith(s_[1]["id"] + ".")]
                    parent = stack[-1][1]["children"] if stack else tree[top_num]
                    parent.append(node)
                    stack.append((depth, node))
                    current_leaf = node

            if not matched and cfg["dotted_sub_pattern"]:
                m = re.match(cfg["dotted_sub_pattern"], line)
                if m:
                    clause_id, title = m.group(1), m.group(2).strip()
                    segs = clause_id.split(".")
                    if int(segs[0]) == top_num and title[:1].isupper():
                        matched = True
                        depth = len(segs)
                        node = {"id": clause_id, "title": title, "page": row["page"],
                                "children": [], "body_lines": []}
                        stack = stack_by_top.setdefault(top_num, [])
                        stack[:] = [s for s in stack if s[0] < depth]
                        parent = stack[-1][1]["children"] if stack else tree[top_num]
                        parent.append(node)
                        stack.append((depth, node))
                        current_leaf = node

            if not matched and top_num not in cfg.get("no_flat_subs_sections", ()):
                for fp in cfg["flat_sub_patterns"]:
                    m = re.match(fp, line)
                    if m:
                        clause_id, title = m.group(1), m.group(2).strip()
                        if not title[:1].isupper():
                            continue
                        stack = stack_by_top.get(top_num, [])
                        group_prefix = stack[-1][1]["id"] if stack else str(top_num)
                        # a flat clause number is only a heading if it is the NEXT expected one in its scope
                        # (one or two numbers may be skipped when OCR missed a heading): a numbered item inside
                        # a clause ("1. In the likelihood ...", "0. You eed ...") restarts or jumps and is body
                        num = int(re.sub(r"\D", "", clause_id) or 0)
                        last = last_flat.get(group_prefix, 0)
                        if not (last + 1 <= num <= last + 3):
                            continue
                        last_flat[group_prefix] = num
                        matched = True
                        parent = stack[-1][1]["children"] if stack else tree[top_num]
                        node = {"id": f"{group_prefix}.{clause_id}", "title": title,
                                "page": row["page"], "children": [], "body_lines": []}
                        parent.append(node)
                        current_leaf = node
                        break

            if not matched and isinstance(top_num, str) and top_num.startswith("Part "):
                # rules v3: a part ("Part d") holds clauses numbered 1, 2, 3 ... that start over in the next part; only the next
                # expected number is a clause, a numbered item inside a clause (1. 2. 3. of a list) is body
                pm = re.match(r"^(\d{1,2})\.\s+([A-Z].*)$", line)
                if pm:
                    num = int(pm.group(1))
                    last = last_flat.get(top_num, 0)
                    if last + 1 <= num <= last + 3:
                        last_flat[top_num] = num
                        matched = True
                        node = {"id": f"{top_num}.{num}", "title": pm.group(2).strip(), "page": row["page"],
                                "children": [], "body_lines": []}
                        tree[top_num].append(node)
                        stack_by_top[top_num] = [(1, node)]
                        current_leaf = node

            if not matched and cfg.get("definition_items", True):
                # F2: a numbered definition list ("13. Day Care Treatment: means ...") inside a Definitions section or clause:
                # each item is its own node, so a chunk never holds several definitions. Only the next expected number counts
                # (one or two may be skipped when a line was lost); a restart at 1 starts a new list in the same scope.
                dm = DEFINITION_ITEM_RE.match(line)
                stack = stack_by_top.get(top_num, [])
                scope = stack[-1][1] if stack else next((t for t in top_walk if t["number"] == top_num), None)
                if dm and scope is not None and not scope["id" if "id" in scope else "number"] == "Front matter" \
                        and any(DEF_SCOPE_RE.search(unicodedata.normalize("NFKC", x["title"])) for x in [t for t in top_walk if t["number"] == top_num] + [n for _, n in stack]):
                    scope_id = str(scope.get("id") or scope["number"])
                    num = int(dm.group(1))
                    # the count runs per top-level section, not per clause: a page can print the items of "B.2" before the
                    # line "B.2 Specific Definitions" itself, so the list continues across the clause heading
                    last = last_def.get(top_num, 0)
                    if last + 1 <= num <= last + 3 or (num == 1 and last >= 1):
                        last_def[top_num] = num
                        matched = True
                        node = {"id": f"{scope_id}.def{num}", "title": dm.group(2).strip(), "page": row["page"],
                                "children": [], "body_lines": []}
                        (scope["children"] if "id" in scope else tree[top_num]).append(node)
                        current_leaf = node

            if not matched and current_leaf is not None:
                current_leaf["body_lines"].append(line)
                current_leaf.setdefault("body_pages", []).append(row["page"])  # parallel to body_lines

            prev_line = line
    return tree, uncovered, skipped


def print_tree(children, indent=1):
    for node in children:
        title = node["title"]
        if len(title) > 70:
            title = title[:67] + "..."
        print(f"{'    ' * indent}{node['id']} {title}  (p{node['page']})")
        print_tree(node["children"], indent + 1)


class PolicyTree(NamedTuple):
    """Everything the tree pass learns about one wording document. A named
    tuple (not a bare tuple) so a new field can be added without breaking every
    caller's unpacking, which is exactly what went wrong when `skipped` was added."""
    pattern: str
    top_walk: list      # top-level nodes in document order (Preamble, 1..N, annexures)
    tree: dict          # top-level number -> list of child nodes
    uncovered: list     # (page, line) seen before any heading matched: a real gap
    skipped: list       # (page, line) on pages skipped by rule (reason in cfg["skip_pages"])
    title_report: dict  # wrapped headings joined, definition terms extracted, terms not found


FRONT_MIN_LINES = 3   # fewer text lines than this before the first heading is a title line, not a preamble


def auto_front_matter(rows, first_head, corrections=()):
    """Rules v3: text that comes BEFORE the first top-level heading (a cover paragraph, "This Policy is a contract of insurance ...") belongs to no
    section and was dropped. When it is at least FRONT_MIN_LINES lines, it becomes a "Front matter" node anchored on its own first line."""
    pre = []
    for row in rows:
        for line in row["text"].splitlines():
            line = apply_corrections(line.strip(), corrections)
            if not line or TOC_LINE_RE.search(line):
                continue
            if row["page"] == first_head["page"] and line == first_head["raw"]:
                if len(pre) < FRONT_MIN_LINES:
                    return []
                first = pre[0]
                return [{"number": "Front matter", "title": "Before the first section", "page": first[0], "bold": None,
                         "raw": first[1], "heading_line": first[1], "heading_in_body": True}]
            pre.append((row["page"], line))
    return []


def build_policy_tree(pid, cfg, rows=None):
    """rows: stripped page rows. Default is the stored file from the pinned extractor; the
    fallback guard passes rows made in memory with the other extractor."""
    rows_given = rows
    if rows is None:
        rows = [json.loads(l) for l in open(cfg["stripped_jsonl"])]
    rows = [dict(r, text=fold_ligatures(r["text"])) for r in rows]
    if cfg.get("tables") and rows_given is None:
        from tables import extract_tables, apply_tables
        rows, _ = apply_tables(rows, extract_tables(cfg["wording_pdf"]))
    corrections = cfg.get("heading_corrections", ())
    skip_pages = cfg.get("skip_pages", {})
    bold = BoldChecker(cfg["wording_pdf"])
    try:
        if cfg.get("exclusion_code_anchor"):
            from chunk_anchor import anchor_rows
            rows = anchor_rows(rows, cfg.get("exclusion_code_anchor_minimal", False))
        live_rows = [r for r in rows if r["page"] not in skip_pages]
        pattern, top_walk = pick_best_top_walk(live_rows, cfg["top_patterns"], cfg["known_gaps"],
                                                bold, corrections)
        last_page = top_walk[-1]["page"] if top_walk else 1
        annexures = find_annexures(live_rows, bold, after_page=last_page, corrections=corrections)
        unnumbered = find_unnumbered_headings(rows, cfg.get("unnumbered_headings", []), bold,
                                              corrections, skip_pages)
        front = []
        for pg in cfg.get("front_matter_pages", {}):
            first = next((l.strip() for r in rows if r["page"] == pg for l in r["text"].splitlines() if l.strip()), None)
            if first:  # the first line anchors the node; it stays in the chunk text (heading_in_body)
                front.append({"number": "Front matter", "title": "Cover page", "page": pg, "bold": None,
                              "raw": apply_corrections(first, corrections), "heading_line": first,
                              "heading_in_body": True})
        if cfg.get("front_matter_auto") and top_walk and not front:
            front = auto_front_matter(live_rows, top_walk[0], corrections)
        top_walk = front + unnumbered + top_walk + annexures
        tree, uncovered, skipped = build_subtree(rows, cfg, top_walk)
        from chunk_titles import fix_titles  # deferred import, same reason as chunk_quality
        title_report = fix_titles(top_walk, tree, bold)
    finally:
        bold.close()
    return PolicyTree(pattern, top_walk, tree, uncovered, skipped, title_report)


def render(pid, pattern, top_walk, tree):
    lines = [f"{'=' * 70}", pid, f"(top-level pattern: {pattern})", f"{'=' * 70}"]
    for sec in top_walk:
        label = f"{sec['number']}." if isinstance(sec["number"], int) else sec["number"] + ":"
        lines.append(f"{label} {sec['title']}  (p{sec['page']}, bold={sec['bold']})")
        import io, contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            print_tree(tree[sec["number"]])
        lines.extend(buf.getvalue().rstrip("\n").splitlines())
    return "\n".join(lines)


def main():
    from chunk_quality import assign_chunk_ids  # deferred: avoids a circular import

    for pid, cfg in CONFIG.items():
        pt = build_policy_tree(pid, cfg)
        print(render(pid, pt.pattern, pt.top_walk, pt.tree))
        if pt.uncovered:
            print(f"  UNCOVERED lines (before any top-level heading matched): {len(pt.uncovered)}")
        if pt.skipped:
            print(f"  SKIPPED by rule: {len(pt.skipped)} lines")

        chunk_ids = assign_chunk_ids(pid, pt.top_walk, pt.tree)
        dupes = {c for c in chunk_ids if chunk_ids.count(c) > 1}
        if dupes:
            print(f"\nDUPLICATE chunk_ids found: {dupes}")
        print()


if __name__ == "__main__":
    main()
