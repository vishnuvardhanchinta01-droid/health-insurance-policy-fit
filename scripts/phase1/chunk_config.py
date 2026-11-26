"""Phase 1, step 6: per-insurer settings for the wording chunker.

Kept separate from the generic chunking code (chunk_section_tree.py and, later,
the full chunker) because the four insurers format headings differently -- this
is data about each document, not chunking logic.

GENERIC_TOP_PATTERNS covers the common top-level numbering conventions seen
across Indian health-insurance wordings. For each document, chunk_section_tree
tries every pattern in this list (plus any per-policy override) and keeps
whichever produces the longest valid section walk -- so a document only needs
an explicit override if none of the generic patterns fit it at all.

GENERIC_EXCL_CODE_RE matches the standard IRDAI exclusion-code citation
"(Code- ExclNN)" in any of its observed spacing/hyphen variants. Exclusion-code
lines are handled as a generic signal (see chunk_section_tree.py), not a
per-insurer pattern, because the same "(Code-ExclNN)" marker is the one thing
that's actually consistent across all four insurers' exclusion sections.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

# Keyword-bearing patterns first: "Section N" / "Article N" / "Clause N" are far less
# ambiguous than a bare number, which can also match a long, bold, sequential list of
# definitions and "win" a pure longest-walk comparison (as it does for Tata). The
# generic bare pattern is the fallback, tried last.
GENERIC_TOP_PATTERNS = [
    r"^Section\s+(\d{1,2})\s*[-–—]\s*(.+)$",       # "Section N - Title"
    r"^Article\s+(\d{1,2})\s*[-–—:]?\s*(.+)$",     # "Article N"
    r"^Clause\s+(\d{1,2})\s*[-–—:]?\s*(.+)$",      # "Clause N"
    r"^Section\s+([A-Z])\s*[.:\-–—]\s+(.+)$",    # "Section A. Title" (rules v2: lettered sections; the separator must be followed
                                                  # by a space, so "Section C.1.1.1.d ..." in running text is not a heading)
    r"^([a-z])\.\s+([A-Z][A-Z0-9 ,&/\-]{3,}?)\s*:?$",  # "a. PREAMBLE:" (rules v3: lowercase-lettered parts, title in capitals)
    r"^(\d{1,2})\.\s+(.+)$",                       # "N. Title"
]

GENERIC_EXCL_CODE_RE = r"\(?\s*Code[\s\-–—\u00ad]*Ex[ce]l\s?[\-–—\u00ad]?\s?(\d{1,2})\s*\)?"

# dotted sub-clause: "3.1" (group-level) or "3.1.1" (leaf) etc. Depth = dot count + 1.
GENERIC_DOTTED_SUB_RE = r"^(\d{1,2}(?:\.\d{1,2}){1,3})\.?\s+(.+)$"

# lettered sub-clause (rules v2): "B.1", "D.1.9.", "E.2.7.1", "C. 10". The first letter names the Section it belongs to; a title follows
# after a space (and an optional dash), so "C.1.1.1.d arising out of ..." and "E.g. 5" are not clauses.
GENERIC_LETTERED_SUB_RE = r"^([A-Z](?:\.\s?\d{1,2}){1,4})\.?\s+(?:[–—\-]\s*)?(.+)$"

# numbered definition item (rules v2): "13. Day Care Treatment: means ..." -- number, capitalised term of at most 80 characters, colon.
# Used only inside a section or clause whose title says "definition(s)", and only for the next expected number (see chunk_section_tree).
GENERIC_DEFINITION_ITEM_RE = r"^(\d{1,3})\.\s+([A-Z][^:]{1,80}:(?:\s.*)?)$"

# Annexures/schedules/appendices are handled as their own pass, not part of the
# sequential N+1 walk -- they use their own lettering/numbering (Tata: "Annexure
# A"; Care/ReAssure/Aspire: roman numerals "Annexure I/II/III...") and come after
# the main numbered sections, so they don't need to fit the 1,2,3... sequence.
# The identifier is restricted to a single capital letter, roman numeral, or
# digits specifically to reject "Schedule of Benefits" / "Schedule is" style
# false positives in running text.
GENERIC_ANNEXURE_RE = r"^(Annexure|Schedule|Appendix)\s+([IVXivx]{1,4}|[A-Z]|\d{1,2})\b\s*[:.\-–—]?\s*(.*)$"

# Standard exclusion-code titles. IRDAI fixes the meaning of each ExclNN code for every insurer, but each
# insurer words the title a little differently. These are the written aliases: a title on the left is
# treated as the same as the one on the right. Add a pair only when the two are the same exclusion.
# (Care says "Maternity", Niva Bupa says "Maternity Expenses": same Excl18.)
EXCL_TITLE_ALIASES = {
    "Maternity Expenses": "Maternity",
}
# Sources for the cross-check, in priority order (the first source in a winning group supplies the
# stored wording). A code gets a table title only if at least EXCL_MIN_AGREE sources agree on it.
EXCL_TABLE_SOURCES = ("care_classic", "niva_reassure", "niva_aspire")
EXCL_MIN_AGREE = 2
# Titles confirmed by the owner against the PDF, for codes the vote cannot decide (no source gives a clean title
# because the code sits at the end of the item, so the title is body text there). Kept apart from the voted
# titles on purpose, with the evidence. Tata wording p12 prints "vii. Treatments received in heath hydros ...
# (Code -Excl13)" and "viii. Dietary supplements and substances ... (Code- Excl14)"; ReAssure 6.13/6.14 and
# Aspire 5.1.12 carry the same sentences. ("heath" is the document's own spelling.)
EXCL_CONFIRMED_TITLES = {
    "13": ("Treatments received in heath hydros, nature cure clinics, spas or similar establishments",
           "Tata wording p12 (owner-checked 2026-11-15); same sentence in ReAssure 6.13 and Aspire 5.1.12"),
    "14": ("Dietary supplements and substances that can be purchased without prescription",
           "Tata wording p12 (owner-checked 2026-11-15); same sentence in ReAssure 6.14"),
}

CONFIG = {
    "tata_medicare_plus": {
        "wording_pdf": ROOT / "data" / "raw" / "tata_medicare_plus" / "policy_wording.pdf",
        "stripped_jsonl": ROOT / "data" / "parsed" / "stripped" / "tata_medicare_plus_wording.jsonl",
        "top_patterns": GENERIC_TOP_PATTERNS,  # "Section N - Title" wins the auto-selection
        # Tata has no dotted numbering at all -- definitions and benefit codes are a flat,
        # non-dotted list nested directly under whichever Section (or group) is active.
        "dotted_sub_pattern": None,
        "flat_sub_patterns": [
            r"^(\d{1,2})\.\s*([A-Z].{2,80})$",
            r"^(B\d{1,2})\.\s*([A-Z].{2,80})$",
        ],
        # Tata groups definitions with roman-numeral markers, not dotted numbers:
        # "i. Standard Definitions" / "ii. Specific Definitions(...)" -- these reset the
        # flat 1..N numbering scope, which is why "1. Accident" and "1. Age" both exist.
        "group_pattern": r"^(i{1,3}|iv)\.\s*(Standard Definitions|Specific Definitions)",
        "known_gaps": {},
        # Exclusions are anchored on their Excl code (chunk_anchor.py): the title can start up to 10 lines
        # before the code, the code can wrap, and for some items it closes the text.
        "exclusion_code_anchor": True,
        # pages 5, 15, 17, 18 are read from the file's own text layer (ocr_pages.arbitrate), where justified lines
        # are letter-spaced like Care's: same verified-only repair and search_text segmentation
        "single_letter_repair": True,
        # Section 3 group headings, consumed IN ORDER (a heading only counts if it is the next expected
        # one, so a stray "Medical Exclusions" in running text cannot create a node). Each: (regex, id,
        # title, depth). "Medical Exclusions" and "Non-Medical Exclusions" each appear twice in the
        # document, once under Standard and once under Specific Exclusions: ids 3.i.2 / 3.i.3 and 3.ii.1 / 3.ii.2.
        "heading_walk": {3: [
            (r"^[iIl|]\.\s+Standard Exclusions\s*$", "i", "Standard Exclusions", 1),
            (r"^1\.\s+Exclusions with waiting periods\s*$", "1", "Exclusions with waiting periods", 2),
            (r"^2\.\s+Medical Exclusions\s*$", "2", "Medical Exclusions", 2),
            (r"^(?:3\.\s*)?Non-Medical Exclusions\s*$", "3", "Non-Medical Exclusions", 2),
            (r"^(?:ii|II|Il|ll)\.\s+Specific Exclusions", "ii", "Specific Exclusions", 1),
            (r"^1\.\s+Medical Exclusions\s*$", "1", "Medical Exclusions", 2),
            (r"^2\.\s+Non-Medical Exclusions\s*$", "2", "Non-Medical Exclusions", 2)]},
        # numbered lists inside an exclusion ("1. Obesity-related cardiomyopathy") are body text, not clauses
        "no_flat_subs_sections": [3],
        # No known_clause_gaps for Tata: definitions 4-7 were once missing from the tree (two-column page 3
        # read out of order); fixed by the page-3 column override in extractors.PAGE_OVERRIDES.
        # (Tata used to need a correction "Section s" -> "Section 5": the old text layer misread the 5. The
        # OCR path re-reads the rendered page, so the correction is gone; see docs/per_insurer_fixes.md.)
        "heading_corrections": [],
        # Page 1 is decorative cover art (partially corrupted: "Pol ic, Woyd\_ng") plus
        # generic policy-issuance boilerplate repeated on every Tata policy's cover --
        # not Preamble content. "Preamble" itself (the real content) starts on page 2
        # with no number of its own, unlike the other three insurers where it's "1.".
        "skip_pages": {},
        # Page 1 is the cover: branding, one generic issuance paragraph, registration lines. Checked
        # against the page-2 Preamble (whole-paragraph similarity 0.03; "statements contained in the
        # Proposal" and "basis of this Policy" appear nowhere else in the wording), so it is NOT
        # duplicated there and is chunked as front matter. Its glyphs are partly corrupted, which
        # flags the chunk suspect (replacement characters).
        "front_matter_pages": {1: "cover page: issuance paragraph not repeated in the Preamble"},
        "unnumbered_headings": [(r"^Preamble\s*$", "Preamble")],
    },
    "care_classic": {
        # D1 fix (rules v1): items whose Excl code closes the item are merged into one heading line (chunk_anchor.py,
        # minimal mode: items with the code on their first line are left alone)
        "exclusion_code_anchor": True,
        "exclusion_code_anchor_minimal": True,
        "wording_pdf": ROOT / "data" / "raw" / "care_classic" / "terms_effective_2025-04-09.pdf",
        "stripped_jsonl": ROOT / "data" / "parsed" / "stripped" / "care_classic_wording.jsonl",
        "top_patterns": GENERIC_TOP_PATTERNS,
        "dotted_sub_pattern": GENERIC_DOTTED_SUB_RE,
        "flat_sub_patterns": [],
        "group_pattern": None,
        "known_gaps": {},
        "heading_corrections": [],
        "skip_pages": {},
        "unnumbered_headings": [],
        # Care's wording has "v i o l e n t"-style single-letter runs; joining runs of 3+
        # single characters is unambiguous (see chunk_quality.collapse_single_letter_runs).
        "single_letter_repair": True,
    },
    "niva_reassure": {
        # D1 fix (rules v1): items whose Excl code closes the item are merged into one heading line (chunk_anchor.py,
        # minimal mode: items with the code on their first line are left alone)
        "exclusion_code_anchor": True,
        "exclusion_code_anchor_minimal": True,
        "wording_pdf": ROOT / "data" / "raw" / "niva_reassure" / "policy_wording.pdf",
        "stripped_jsonl": ROOT / "data" / "parsed" / "stripped" / "niva_reassure_wording.jsonl",
        "top_patterns": GENERIC_TOP_PATTERNS,
        "dotted_sub_pattern": GENERIC_DOTTED_SUB_RE,
        "flat_sub_patterns": [],
        "group_pattern": None,
        "known_gaps": {},
        "heading_corrections": [],
        "skip_pages": {},
        "unnumbered_headings": [],
        "skip_lines": [(1, r"^ReAssure$", "cover title, repeated from the page-1 banner"),
                       (1, r"^Policy Document$", "cover title, repeated from the page-1 banner")],
    },
    "niva_aspire": {
        # D1 fix (rules v1): items whose Excl code closes the item are merged into one heading line (chunk_anchor.py,
        # minimal mode: items with the code on their first line are left alone)
        "exclusion_code_anchor": True,
        "exclusion_code_anchor_minimal": True,
        "wording_pdf": ROOT / "data" / "raw" / "niva_aspire" / "policy_wording.pdf",
        "stripped_jsonl": ROOT / "data" / "parsed" / "stripped" / "niva_aspire_wording.jsonl",
        "top_patterns": GENERIC_TOP_PATTERNS,
        "dotted_sub_pattern": GENERIC_DOTTED_SUB_RE,
        "flat_sub_patterns": [],
        "group_pattern": None,
        "known_gaps": {},
        "heading_corrections": [],
        "skip_pages": {},
        "unnumbered_headings": [],
        "known_clause_gaps": {
            "2.1": {5: "the source PDF prints 2.1.4 and 2.1.5 fused as \"2.1.4.2.1.5.\" with no text for 2.1.5 "
                       "(pypdf and pdfplumber agree), so there is nothing to chunk."},
        },
        "skip_lines": [(1, r"^Aspire$", "cover title, repeated from the page-1 banner"),
                       (1, r"^Policy Wordings$", "cover title, repeated from the page-1 banner")],
    },
}
