# Parser comparison: pypdf vs pdfplumber

Phase 1 skipped a dedicated step-2 comparison pass in favour of going straight to
step 3, but step 6 (chunking) ran into a real, document-specific extraction bug
that made this comparison necessary after all: Niva Aspire's wording PDF splits
words mid-token with pypdf ("Pr eamble" instead of "Preamble"). This file records
a like-for-like measurement across all four wording PDFs so the choice of
extractor per document is a measured decision, not a guess generalised from one
document.

## Method

Mid-word split count: a line ending in a short fragment (<=6 letters, excluding
common short words and list markers like "a"/"b"/"c"/roman numerals) immediately
followed by a letters-only continuation on the next line, with no space between
them once the line break is removed. This is a heuristic, not a dictionary check
-- it under- and over-counts a little, but it is applied identically to both
libraries' output, so the *relative* comparison between them is what matters.

Visual check: for each document, also read a few pages of each library's raw
`extract_text()` output directly, since a split-word count alone doesn't capture
whole-document reading-order failures (see Care Classic below).

## Results

> **SUPERSEDED 2026-11-15.** The numbers below came from a split-word heuristic whose code is not in the repository and could not be reproduced. The current, reproducible numbers are in the section "Extractor rule, regenerated" at the end of this file (scripts/phase1/extractor_rule.py). Kept for history only.


| policy | pypdf splits | pdfplumber splits | pdfplumber reading order |
|---|---|---|---|
| tata_medicare_plus | 276 | 331 | **broken** -- garbles text, see below |
| care_classic | 24 | 328 | **broken** -- interleaves its two text columns word-by-word |
| niva_reassure | 72 | 161 | clean |
| niva_aspire | 303 | 186 | clean (pypdf is the broken one here) |

Care Classic example, pdfplumber's own `extract_text()`, page 2, first lines:
```
1. Preamble 2.1.2. AYUSH Hospital is a healthcare facility wherein
medical/surgical/para-surgical treatment procedures
The proposal and declaration given by the proposer and other and interventions are carried out by AYUSH Medical
```
Column 1 ("1. Preamble / The proposal and declaration...") and column 2
("2.1.2. AYUSH Hospital.../interventions are carried out...") are interleaved
line-by-line. pypdf extracts this page as a single clean column -- it evidently
handles this specific two-column layout correctly, while pdfplumber's default
settings don't.

Tata Medicare Plus shows the same kind of breakdown on pdfplumber (page 3):
```
equipped operation theatre 9. Cumulative Bonus
where surgical procedures are
Cumulative Bonus means any increase or
```
-- unrelated fragments interleaved, versus a clean sequential read with pypdf.

## Decision (automatic, not hand-picked) -- this is rules v1

> **SUPERSEDED 2026-11-15.** The numbers below came from a split-word heuristic whose code is not in the repository and could not be reproduced. The current, reproducible numbers are in the section "Extractor rule, regenerated" at the end of this file (scripts/phase1/extractor_rule.py). Kept for history only.


The choice above was made by reading pages by eye. Replaced with an automatic,
data-driven rule so a 5th/6th insurer (the step-9 generalisation test) doesn't
need a human to eyeball pages first: for each document, compute the **split-
word rate** (splits per 1000 characters) for each extractor and pick the
lower one. This is the sole metric -- a split word breaks heading regex
matching outright, and it alone reproduces the visually-verified correct
choice for all four documents.

| policy | pypdf split-rate | pdfplumber split-rate | winner |
|---|---|---|---|
| tata_medicare_plus | 3.15 | 3.77 | pypdf |
| care_classic | 0.15 | 2.22 | pypdf |
| niva_reassure | 0.61 | 1.37 | pypdf |
| niva_aspire | 3.43 | 2.15 | **pdfplumber** |

**Column-interleaving rate dropped, not fixed.** A second metric was tried
(lines with 2+ clause-number-like markers, meant to catch two text columns
being read line-by-line instead of column-by-column) and found unreliable:
it reported 0.00 for both extractors on Tata despite a real, visually-
confirmed column-mixing bug on page 7 with pdfplumber ("2. Policy B3. Post-
Hospitalization...", a digit-marker next to a *letter*-prefixed benefit code).
Broadening the marker pattern to also catch letter+digit codes (e.g. "B13")
was tried as a direct fix and still didn't catch it (pdfplumber reported 0.00
even with the broadened pattern) -- the actual interleaving on that page
doesn't reliably produce 2+ markers on one line, it's inherent to how
pdfplumber threads two columns through running prose. Rather than keep a
metric that's been shown wrong twice, it's dropped entirely; split-rate alone
decides the extractor, and is the only number that was ever load-bearing.

**Result, frozen as rules v1**: **pypdf** for tata_medicare_plus,
care_classic, niva_reassure wording (and all CIS documents); **pdfplumber**
for niva_aspire wording only. This reproduces the choice already made in
`scripts/phase1/strip_headers.py` during step 5 exactly -- Care Classic's and
Niva ReAssure's chunk output is unaffected by this measurement (no extractor
change for either), confirmed directly: `tests/phase1/test_chunk_quality.py`
rebuilds all four documents' chunk_ids under both extractors and reports
niva_reassure and niva_aspire identical either way, and tata_medicare_plus /
care_classic as an *expected* mismatch (the documented case where the
non-default extractor garbles text).

## Blind spot of the split-word rate, and the structural guard behind it (added 2026-11-15)

> **SUPERSEDED 2026-11-15.** The numbers below came from a split-word heuristic whose code is not in the repository and could not be reproduced. The current, reproducible numbers are in the section "Extractor rule, regenerated" at the end of this file (scripts/phase1/extractor_rule.py). Kept for history only.


The split-word rate counts only words broken at a line end ("Pr eamble"). It cannot see the other
way an extractor fails: reading two text columns line by line, so a heading is swallowed into the
middle of another line. That failure produces few split words and so is invisible to the rate.

What the structural guard (scripts/phase1/chunk_guard.py: contiguous numbering, walk not stopped
early, no undeclared lines before the first heading, no empty top-level node) says when each
document is run through the pinned extractor and through the other one:

| policy | pinned (rate) | guard on pinned | guard on the other extractor |
|---|---|---|---|
| tata_medicare_plus | pypdf (3.15 vs 3.77) | clean | FAILS: 349 lines before the first heading |
| care_classic | pypdf (0.15 vs 2.22) | clean | FAILS: 2,191 lines before the first heading |
| niva_reassure | pypdf (0.61 vs 1.37) | clean | clean |
| niva_aspire | pdfplumber (2.15 vs 3.43) | clean | clean |

Reading it:
- Tata is the blind-spot case. The rates differ by only 20% and both are high, so the rate barely
  separates the two extractors, yet pdfplumber is structurally unusable on Tata. The eye check
  decided Tata, not the rate.
- ReAssure shows the rate can also over-penalise: pdfplumber's rate is 2.2x worse, but it builds
  the same tree.
- So the rate stays the first filter (it is cheap and it is the only number that predicts
  mid-word breaks, which break heading regexes), and the guard is the second check. If the pinned
  extractor fails the guard, the chunker tries the other one in memory and uses it only if it has
  strictly fewer problems; every chunk then carries extractor_fallback=true. If both fail, the
  pinned tree is kept and the issues are printed. Pins live in manifest.csv (column `extractor`).
- Limit: the guard only checks the top-level structure. It would not notice interleaving that
  scrambles sentences inside a clause but leaves headings intact.

Environment drift found while testing (not a parser-quality result): re-running strip_headers.py
with the pypdf installed today (6.9.1) does not reproduce the stored data/parsed/stripped files.
Pages differing: tata wording 24/26, niva_reassure wording 20/45, care wording 1/37, care cis 1/13;
niva_aspire (pdfplumber) and the other CIS files are byte-identical. Fresh pypdf output has slightly
more mid-word splits on Tata (216 vs 171 hits) and ReAssure (66 vs 53). The stored files were made
elsewhere (cached bytecode shows a Python 3.10 environment) and are kept as they are, because the
owner's page checks were made against them. requirements.txt does not pin pypdf (or list
pdfplumber), so the stored text cannot be regenerated exactly yet.

### Resolution of the environment drift (2026-11-15)

pypdf versions tried against the stored stripped files (pages identical to the stored file; the
stored files were made in a Python 3.10 environment that is no longer on this machine):

| pypdf | tata wording /26 | reassure wording /45 | care wording /37 | care cis /13 |
|---|---|---|---|---|
| 5.4.0 | 16 | 33 | 36 | 12 |
| 5.9.0 to 6.5.0 | 16 | 28 | 36 | 12 |
| 6.9.0 to 6.12.0 (6.9.1 was installed) | 2 | 25 | 36 | 12 |
| 6.15.0, 6.18.0 | 16 | 28, 40 | 36 | 12 |
| 6.20.0 to 6.21.4 | 19 | 45 | 37 | 12 |
| 7.1.0 | 1 | 20 | 37 | 13 |

No version reproduces all four. 6.21.x is the closest (ReAssure and Care wording exact). Pinned:
pypdf==6.21.2, pdfplumber==0.11.9, pdfminer.six==20251230 in requirements.txt, installed in the
project's .venv (the system Python is Homebrew-managed and was left alone). The stripped files were
regenerated under the pin; the previous ones are kept in data/parsed/stripped_v0_unpinned/.

What changed: tata wording 7 pages (47 lines: some spaces gained, some lost, e.g. "consultationor"
appears and "w i th" becomes "with"; tokens not found in the other wordings 879 vs 854 before, so
slightly worse) and care cis page 2 (one missing space). The other six files are byte-identical.
The four rate extractors use pdfplumber only; regenerated under the pinned stack all 8 rates and
rules files are byte-identical to the confirmed ones, so no cells differ.

## Extractor rule, regenerated (2026-11-15)

Source: `.venv/bin/python scripts/phase1/extractor_rule.py`, pinned stack (pypdf 6.21.2, pdfplumber 0.11.9,
pdfminer.six 20251230), including the Tata page-3 column override. Rule: (1) an extractor that fails the
structural guard (numbering, early stop, undeclared lines, front matter running on, heading length,
clause-level numbering in Definitions) is vetoed; (2) among the rest, the lowest fragment rate wins.
Fragment rate = 1-2 letter tokens that are not real words ("Pr eamble", "Da y"), per 1000 characters.

| policy | extractor | fragments | per 1k | structural guard |
|---|---|---|---|---|
| tata_medicare_plus | pypdf | 527 | 6.06 | clean |
| tata_medicare_plus | pdfplumber | 2841 | 32.49 | VETO: front matter runs past its declared pages (heading missed) |
| care_classic | pypdf | 1155 | 7.17 | clean |
| care_classic | pdfplumber | 179 | 1.21 | VETO: 2,191 lines before the first heading |
| niva_reassure | pypdf | 168 | 1.42 | clean |
| niva_reassure | pdfplumber | 109 | 0.93 | clean |
| niva_aspire | pypdf | 413 | 4.68 | VETO: clause 2.1.6 missing (broken across lines) |
| niva_aspire | pdfplumber | 139 | 1.61 | clean |

Rule picks: tata pypdf, care pypdf, aspire pdfplumber (all equal to the pins in manifest.csv) and
niva_reassure pdfplumber.

**ReAssure: the pin stays pypdf (owner decision, 2026-11-15).** The rule prefers pdfplumber (0.93 against
1.42 per 1k; pypdf leaves about 11 stray "c" fragments such as "c overed"). Both extractors build the same
tree and the same chunk ids, so nothing downstream depends on it. The difference is declared in
`extractor_rule.py` (ACCEPTED_DIFFERENCES) so the script reports it as accepted rather than as a mismatch.
The cost of the choice: ReAssure's one suspect chunk (3.1.31) and the few "c overed"-style splits come from pypdf.

Per-page override (not an extractor switch): Tata wording page 3 is re-read column by column
(extractors.PAGE_OVERRIDES), because the pinned extractor read the numbers 4. 5. 6. 7. of the left column apart
from their titles. After it, Tata definitions run 1..39 in order. See docs/per_insurer_fixes.md.

## Tata wording is OCR output (added 2026-11-15)

Everything above about pypdf versus pdfplumber on Tata's wording is moot: the file is an Acrobat "Paper Capture" scan
(inventory.py / scan_detect.py: producer, ClearScan-style fonts on all 26 pages, full-page images on 22), and its text
layer is OCR with errors. Tata's wording is now re-read with tesseract from the rendered pages (ocr_pages.py), so its
text is identical whichever extractor is pinned (tests/phase1/test_extractor_guard.py checks this). The extractor
rule and its table apply to the native files only; the Tata rows of the table above describe the old text layer.
The other 11 PDFs of the four policies are native and unaffected.
