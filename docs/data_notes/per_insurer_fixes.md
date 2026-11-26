# Per-insurer fixes in the wording chunker (Phase 1)

Every place where one insurer needed its own setting, listed so step 9 can count how many fixes
each new insurer needs (the generalisation measure). All live in scripts/phase1/chunk_config.py
unless stated. Generic rules (heading score, exclusion codes, annexure pass, size cap) are not listed.

| insurer | fix | why (evidence) | kind |
|---|---|---|---|
| tata_medicare_plus | heading_corrections: `Section s -` -> `Section 5 -` | pypdf and pdfplumber both read the digit 5 as the letter "s" in "Section s - Claims Procedure and Claims Payment". Confirmed by the content that follows (a claims procedure). Without it the walk stopped at Section 4 and sections 5-6 were lost. | text correction |
| tata_medicare_plus | front_matter_pages {1: reason} | cover page: issuance paragraph, branding, registration lines. Compared with the page-2 Preamble (similarity 0.03; its distinctive sentences appear nowhere else), so it is chunked as front matter. Corrupted glyphs (U+FFFD) flag it suspect. | declared front matter |
| tata_medicare_plus | unnumbered_headings: `Preamble` | the Preamble has no number (the other three insurers number it "1."). | heading rule |
| tata_medicare_plus | dotted_sub_pattern none, flat_sub_patterns, group_pattern | no dotted numbering; definitions are flat lists under roman-numeral groups (i. Standard, ii. Specific) that restart at 1. | structure |
| care_classic | single_letter_repair (verified joins only) | letter-spaced runs like "v i o l e n t". The text layer also drops the spaces BETWEEN words, so a blind join glues words ("insurancecompany"). A run is rejoined in the displayed text only if the joined word occurs elsewhere in the corpus: 18 of 71 runs qualify. The other 53 stay as extracted, their pieces are flagged suspect, and 44 of them are segmented into words in search_text only (frequency from the four wordings, checked against /usr/share/dict/words; 9 refused). | text repair |
| niva_reassure | skip_lines (2) | cover title lines "ReAssure", "Policy Document" repeated from the page-1 banner. | declared skip |
| niva_aspire | wording extractor = pdfplumber (strip_headers.py SCOPE) | pypdf splits words mid-token (164 breaks in 36 pages). Chosen by split-word rate, see parse_comparison.md. | extractor |
| niva_aspire | skip_lines (2) | cover title lines "Aspire", "Policy Wordings". | declared skip |

Open (not fixed, owner to decide): Tata section 5 and Care annexure titles that wrap onto a second line
keep only the first line in the stored title ("Claims Procedure and Claims" is missing "Payment").

Also not a fix but a per-insurer property: CIS row structure. Tata's CIS exposes all 13 IRDAI template rows;
Care's text layer emits labels out of order (rows found 1,2,3,5,4,...,12,11,13), and ReAssure/Aspire expose
only 3 row titles, so those three CIS files are chunked without row labels (row_structure = none).

Generic (not per insurer) rules added in the same round, listed here so they are not mistaken for fixes:
exclusion-title table (Care + ReAssure + Aspire, at least 2 of 3 agree, alias list in chunk_config.py),
wrapped-heading join (bold, title unfinished, never a sub-heading), definition term as title.

## Added 2026-11-15 (final round before the golden files)

| insurer | fix | why (evidence) | kind |
|---|---|---|---|
| tata_medicare_plus | page override, wording p3: columns (extractors.PAGE_OVERRIDES: split at x=215.5, footer dropped except a bare page number) | two-column definitions page; the pinned extractor read the numbers 4. 5. 6. 7. apart from their titles, so definitions 4 to 7 were missing from the tree and their text sat inside 1.i.3. After the override Tata definitions run 1..39 in order, and test_page_override.py locks it. Time-boxed attempt: worked, so no chunk needed the text_quality "mixed_definitions" flag. | page override |
| niva_aspire | known_clause_gaps "2.1": {5: reason} | source PDF prints "2.1.4.2.1.5." with no text; both extractors agree | declared source defect |
| niva_reassure | pin stays pypdf although extractor_rule.py prefers pdfplumber | identical trees and chunk ids; owner decision | accepted difference |

Generic (not per insurer): heading-length guard (no heading over 20 words, none containing "means"); headings
that carried body text keep the whole line in the chunk text with a short label or none.

## Added 2026-11-15 (Tata OCR finding)

| insurer | fix | why (evidence) | kind |
|---|---|---|---|
| tata_medicare_plus | OCR path for flagged pages (ocr_pages.py): render 300 dpi, XY-cut layout, tesseract psm 6 per block, footer + page number + cover contact block cut | the wording PDF is an Acrobat "Paper Capture" scan (producer, ClearScan fonts on 26 pages, full-page images on 22); its text layer misreads codes and orders columns wrongly | OCR re-read (automatic, from scan_detect.py) |
| tata_medicare_plus | exclusion_code_anchor + heading_walk[3] + no_flat_subs_sections [3] | exclusions are `marker + title (Code- Excl NN)` with titles up to 10 lines before the code, wrapped codes, numbered lists inside an exclusion; section 3 has Standard / Specific groups | structure |
| tata_medicare_plus | (removed) heading correction "Section s" -> "Section 5"; (removed) page-3 column override; (removed) known_clause_gaps | all three were workarounds for the old text layer; the OCR text needs none of them | superseded |
| tata_medicare_plus | standard-table title replaces a mismatching OCR title (Excl03) | OCR read "(c)30DaysWaiting Period" | title |

Generic changes in the same round (not per insurer): a keyword heading ("Section N - Title") needs no boldness
(boldness cannot be read where the text layer is the old OCR); a flat clause number is only accepted if it is the next
expected one in its scope (a numbered item inside a clause is body text); wrapped-title joins tolerate unknown
boldness; every exclusion-code node keeps its heading line in the chunk text (Excl12 had no chunk at all because its
whole statement was the heading, in every policy).
