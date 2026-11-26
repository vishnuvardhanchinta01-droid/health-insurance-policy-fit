#!/usr/bin/env python3
"""Phase 1, step 6: structural checks on a section tree, shared by the tests and by the
extractor-fallback guard (item 6).

A top-level numbering walk (1, 2, 3 ...) can go wrong two ways: a heading is missed in
the middle (1, 2, 4), or the walk stops early because one heading did not match and
every later section then looks like it is out of sequence. Both are visible as a gap or
as a leftover candidate, so they can be checked without knowing the insurer.

A gap is only allowed if the insurer's config declares it in known_gaps as
{number: "reason"}. An undeclared gap is a failure, so a silently missing section
(like Tata's "Section s" that was really Section 5) cannot slip past again.
"""
import re

ROMAN = {"I": 1, "V": 5, "X": 10}


def roman_to_int(s):
    total, prev = 0, 0
    for ch in reversed(s.upper()):
        v = ROMAN.get(ch)
        if v is None:
            return None
        total += -v if v < prev else v
        prev = max(prev, v)
    return total


def annexure_index(ident):
    """'I'..'V' -> 1..5, 'A'..'Z' -> 1..26, '3' -> 3. Roman wins for I, V, X strings of length >= 2
    or when it is a valid numeral; a lone 'I' or 'V' is read as roman (Care/ReAssure/Aspire)."""
    if ident.isdigit():
        return int(ident)
    if re.fullmatch(r"[IVX]+", ident.upper()) and (len(ident) > 1 or ident.upper() in ("I", "V", "X")):
        return roman_to_int(ident)
    if len(ident) == 1 and ident.isalpha():
        return ord(ident.upper()) - 64
    return None


def numbering_issues(top_walk, known_gaps):
    """List of human-readable problems; empty list means contiguous."""
    issues = []
    for num, why in (known_gaps or {}).items():
        if not isinstance(why, str) or len(why.strip()) < 10:
            issues.append(f"known_gaps[{num}] has no written reason")

    ints = [n["number"] for n in top_walk if isinstance(n["number"], int)]
    expected = 1
    for num in ints:
        while expected in (known_gaps or {}) and expected != num:
            expected += 1
        if num != expected:
            issues.append(f"top-level numbering jumps: expected {expected}, found {num} (undeclared gap)")
            expected = num
        expected += 1

    ann = [n["number"] for n in top_walk
           if isinstance(n["number"], str) and re.match(r"^(Annexure|Schedule|Appendix) \S", n["number"])]
    by_kind = {}
    for a in ann:
        kind, ident = a.split(" ", 1)
        by_kind.setdefault(kind, []).append((a, annexure_index(ident)))
    for kind, items in by_kind.items():
        idxs = [i for _, i in items]
        if None in idxs:
            issues.append(f"{kind}: unreadable identifier in {[a for a, _ in items]}")
        elif idxs != list(range(1, len(idxs) + 1)):
            issues.append(f"{kind} sequence is not 1..{len(idxs)}: {[a for a, _ in items]}")
    return issues


def clause_gap_report(top_walk, tree, definitions_re):
    """Clause-level numbering inside Definitions sections. For every group of clauses that share a
    parent (Care 2.1.x, ReAssure 3.1.x, Tata 1.i.x, ...) compare the last number of each clause id
    with 1..max. Returns {parent_id: {"count": n, "max": m, "missing": [..], "misplaced": [..],
    "duplicate": [..]}} where "misplaced" = a number that appears after a larger one (column order)."""
    from collections import Counter
    report = {}

    def last_num(clause_id):
        m = re.search(r"(\d+)$", clause_id)
        return int(m.group(1)) if m else None

    def walk(children, parent):
        groups = [c for c in children if c["children"]]
        if children and len(groups) < len(children):  # a list of clauses, not a list of sub-groups
            nums = [last_num(c["id"]) for c in children]
            nums = [n for n in nums if n is not None]
            if nums:
                seen_max, misplaced = 0, []
                for n in nums:
                    if n < seen_max:
                        misplaced.append(n)
                    seen_max = max(seen_max, n)
                report[parent] = {
                    "count": len(nums), "max": max(nums),
                    "missing": sorted(set(range(1, max(nums) + 1)) - set(nums)),
                    "misplaced": misplaced,
                    "duplicate": sorted(k for k, v in Counter(nums).items() if v > 1)}
        for c in children:
            if c["children"]:
                walk(c["children"], c["id"])

    for sec in top_walk:
        if isinstance(sec["number"], int) and definitions_re.search(sec["title"]):
            walk(tree[sec["number"]], str(sec["number"]))
    return report


def clause_gap_issues(report, known):
    """known = cfg["known_clause_gaps"] = {parent_id: {number: "reason"}}. Every missing, misplaced or
    duplicated number must be declared with a real reason, and a declaration that no longer matches
    a real gap is itself an issue (so declarations cannot go stale)."""
    issues = []
    for parent, r in report.items():
        declared = (known or {}).get(parent, {})
        actual = set(r["missing"]) | set(r["misplaced"]) | set(r["duplicate"])
        for n in sorted(actual - set(declared)):
            kind = "missing" if n in r["missing"] else "out of order" if n in r["misplaced"] else "duplicated"
            issues.append(f"clause {parent}.{n} is {kind} and not declared in known_clause_gaps")
        for n in sorted(set(declared) - actual):
            issues.append(f"known_clause_gaps declares {parent}.{n} but it is not a gap (stale)")
    for parent, nums in (known or {}).items():
        for n, why in nums.items():
            if not isinstance(why, str) or len(why.strip()) < 15:
                issues.append(f"known_clause_gaps[{parent}][{n}] has no written reason")
    return issues


def walk_stopped_early(rows, top_walk, pattern, is_bold, skip_pages=()):
    """After the last numbered section, is there still a HEADING-shaped line numbered
    last+1 on a later page? If so the walk probably stopped at a missed heading.
    "Heading-shaped" uses the same score as the main walk (bold, short, capitalised):
    a bare "7. Any other necessary information," is just a list item in the claims
    section and must not count. is_bold(page, line) -> True/False/None."""
    from chunk_section_tree import score_heading, SCORE_THRESHOLD
    ints = [n for n in top_walk if isinstance(n["number"], int)]
    if not ints or not pattern:
        return []
    last = ints[-1]
    hits = []
    for row in rows:
        if row["page"] in skip_pages or row["page"] < last["page"]:
            continue
        for line in row["text"].splitlines():
            line = line.strip()
            m = re.match(pattern, line)
            if m and int(m.group(1)) == last["number"] + 1:
                if score_heading(m.group(2), bool(is_bold(row["page"], line))) >= SCORE_THRESHOLD:
                    hits.append((row["page"], line))
    return hits


# ---------- structural guard and extractor fallback (Phase 1 step 6, item 6) ----------
import json
import re as _re
from typing import NamedTuple

from glyphs import fold_ligatures


class Resolved(NamedTuple):
    pt: object            # PolicyTree actually used
    rows: list            # stripped page rows that tree was built from
    extractor: str        # extractor whose text was used
    fallback: bool        # True if we switched away from the pinned extractor
    pinned_issues: list   # what was wrong with the pinned extractor's tree
    used_issues: list     # what is still wrong with the tree we kept (empty = clean)


def structural_issues(cfg, pt, rows, is_bold):
    """Insurer-independent sanity checks on a tree. Empty list = structurally sound."""
    issues = list(numbering_issues(pt.top_walk, cfg.get("known_gaps", {})))
    early = walk_stopped_early(rows, pt.top_walk, pt.pattern, is_bold, cfg.get("skip_pages", {}))
    if early:
        issues.append(f"walk may have stopped early: heading-like line {early[0][1]!r} on p{early[0][0]}")
    declared = [(pg, _re.compile(rx)) for pg, rx, _ in cfg.get("skip_lines", [])]
    undeclared = [(pg, ln) for pg, ln in pt.uncovered
                  if not any(p == pg and rx.match(ln) for p, rx in declared)]
    if undeclared:
        issues.append(f"{len(undeclared)} line(s) before the first heading with no declared skip rule, "
                      f"e.g. p{undeclared[0][0]}: {undeclared[0][1]!r}")
    # front matter is a node that swallows everything until the next heading, so a missed heading
    # would hide inside it: it must stay on its declared pages, and every declared unnumbered
    # heading (Tata's "Preamble") must have been found.
    declared_front = set(cfg.get("front_matter_pages", {}))
    for sec in pt.top_walk:
        if sec["number"] == "Front matter":
            runaway = sorted(set(sec.get("body_pages", [])) - declared_front)
            if runaway:
                issues.append(f"front matter runs past its declared pages onto {runaway}: a heading was missed")
    found_titles = {n["number"] for n in pt.top_walk}
    for _, title in cfg.get("unnumbered_headings", []):
        if title not in found_titles:
            issues.append(f"declared unnumbered heading {title!r} was not found")
    from chunk_titles import DEF_SECTION_RE, MAX_TITLE_WORDS, MEANS_RE
    from chunk_quality import walk_all
    for n in walk_all(pt.top_walk, pt.tree):  # heading-length guard: a heading is not body text
        t = n["title"]
        if len(t.split()) > MAX_TITLE_WORDS or MEANS_RE.search(t):
            issues.append(f"heading {n.get('id') or n['number']} carries body text: {t[:60]!r}")
    issues += clause_gap_issues(clause_gap_report(pt.top_walk, pt.tree, DEF_SECTION_RE),
                                cfg.get("known_clause_gaps", {}))
    for sec in pt.top_walk:
        if not sec.get("body_lines") and not pt.tree[sec["number"]]:
            issues.append(f"top-level node {sec['number']!r} has no text and no children")
    return issues


def _tree_and_issues(pid, cfg, rows):
    from chunk_section_tree import build_policy_tree, BoldChecker
    pt = build_policy_tree(pid, cfg, rows=rows)
    bold = BoldChecker(cfg["wording_pdf"])
    try:
        issues = structural_issues(cfg, pt, rows, bold.is_bold)
    finally:
        bold.close()
    return pt, issues


def rows_from_other_extractor(pid, cfg, name):
    """Re-extract and re-strip the wording with extractor `name`, in memory (no file written)."""
    from strip_headers import extract_pages, strip_pages, SCOPE
    pages = extract_pages(cfg["wording_pdf"], name, pid, "wording")
    rows = strip_pages(pages, pid, "wording", SCOPE[pid]["uin"])[0]
    return rows


def prepare_rows(rows, cfg):
    """Rules v2 on the stored stripped rows: F4 fold ligature glyphs (files made before the fold still carry them);
    F3 (only when cfg["tables"]) replace each data table's prose lines by a table block (see tables.py)."""
    rows = [dict(r, text=fold_ligatures(r["text"])) for r in rows]
    if cfg.get("tables"):
        from tables import extract_tables, apply_tables
        rows, _ = apply_tables(rows, extract_tables(cfg["wording_pdf"]))
    return rows


def resolve_policy_tree(pid, pinned_rows=None, pinned=None):
    """Tree from the pinned extractor; if the guard finds problems, try the other extractor and
    keep it only if it has strictly fewer problems. Both failing keeps the pinned tree and
    reports its issues, so a human sees it instead of a silent switch.
    pinned_rows / pinned exist so tests can simulate a bad pin."""
    from chunk_config import CONFIG
    from extractors import pinned_extractor, other_extractor
    cfg = CONFIG[pid]
    pinned = pinned or pinned_extractor(pid, "wording")
    rows = pinned_rows if pinned_rows is not None else [json.loads(l) for l in open(cfg["stripped_jsonl"])]
    rows = prepare_rows(rows, cfg)
    pt, issues = _tree_and_issues(pid, cfg, rows)
    if not issues:
        return Resolved(pt, rows, pinned, False, [], [])
    alt = other_extractor(pinned)
    alt_rows = prepare_rows(rows_from_other_extractor(pid, cfg, alt), cfg)
    pt2, issues2 = _tree_and_issues(pid, cfg, alt_rows)
    if len(issues2) < len(issues):
        return Resolved(pt2, alt_rows, alt, True, issues, issues2)
    return Resolved(pt, rows, pinned, False, issues, issues)
