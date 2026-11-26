# Log

## 2026-11-13
- Chose health insurance policy-fit assistant (RAG first, then cost engine, agent, review queue).
- Candidate policies: Activ One MAX (Aditya Birla), Care Classic, Tata AIG Medicare Plus. Backup: Manipal ProHealth Select.
- First check: Activ One wording link shows UIN ADIHLIP24097V012324; CIS and rate chart show ADIHLIP27048V022627.
  Need the wording that matches the CIS and rate chart.
- Downloads are blocked from the cloud workspace and from the linked computer's shell (network allowlist),
  so documents are downloaded by running scripts/download_and_check.py in your own terminal.

## Decisions to record here
- Prompts for baselines A and B are fixed in scripts/run_baseline.py; note any change and why.
- Found Tata AIG Medicare Plus wording and CIS; both show UIN TATHLIP21253V022021, same as the rate chart. Added to manifest.

## 2026-11-13 - Phase 0 document check
- Tata Medicare Plus: wording, CIS, rate chart all show TATHLIP21253V022021. COMPLETE.
- Care Classic: wording and CIS show CHIHLIP26048V022526. Rate chart still to be saved by hand (Print to PDF).
- Activ One: ABHI's own site serves two versions at once. Wording (MAX and NXT links, 55-56p) and prospectus show ADIHLIP24097V012324. CIS and the MAX/NXT/VYTL rate charts show ADIHLIP27048V022627. No complete set on either UIN, so premiums from the new chart cannot be tied to the old wording. Decision pending: swap ABHI for another insurer.
- Scripts: UIN report now groups by UIN and says COMPLETE / missing X (majority vote was misleading). pypdf font warnings silenced.
- Care Classic rate chart saved (1 very tall page, ~13k chars of text). Care Classic is now COMPLETE on CHIHLIP26048V022526.
- Candidate 3rd insurer: Niva Bupa ReAssure 2.0. CIS, wording and prospectus all show NBHHLIP27054V032627. Rate cards on Niva Bupa's site are for other UINs (ReAssure NBHHLIP26050V042526, and ReAssure 3.0), so the matching rate chart is still to be found (maybe annexed in the prospectus).
- ReAssure 2.0 prospectus (34p) has only a benefit illustration on p34 (a few ages, 5 lakh SI, Zone 1), not a full rate chart. niva_reassure_2 stays as clause-only unless a matching chart turns up.
- Added niva_reassure_3 (CIS, wording, rate chart, prospectus) to the manifest to test for a complete set.
- ReAssure 3.0: CIS and wording both NBHHLIP27059V022627 (match). Prospectus is an older UIN NBHHLIP26047V012526 (not needed, ignore). Rate chart ReAssure-3.0_1.pdf gave HTTP 404 to the script; research tool saw no UIN in its text, so it cannot be tied to the wording yet.
- Decision: cost engine runs on Tata Medicare Plus and Care Classic (verified complete sets). ReAssure 3.0 is clause/fit only unless its rate chart can be verified. Start Phase 1 on these.
- Goal raised to 4 policies with complete sets. Found by search: original Niva Bupa ReAssure (CIS, wording, rate chart all NBHHLIP26050V042526 per research tool) and Niva Bupa Aspire (wording and rate chart NBHHLIP26049V022526, but CIS shows NBHHLIP26042V022526). Added to manifest for the script to verify.
- Proposed extension (not a must-have): user uploads their own policy documents and runs the analysis. Decide after the core eval works.
- Aspire: wording and rate chart show NBHHLIP26049V022526; CIS shows NBHHLIP26042V022526 (insurer publishes it this way). Kept as 4th policy. CIS is summary only, wording wins, no CIS-only fact is used as ground truth.
- Final decision (supersedes the earlier "cost engine on Tata and Care" line): four policies in scope = tata_medicare_plus, care_classic, niva_reassure, niva_aspire. Cost engine runs on all four. niva_reassure_2/_3 and abhi_activone_* are kept only as examples.
- Phase 1 started (parse and chunk). No API credits needed. API key and baseline runs wait until needed.
- Phase 1 plan saved to docs/phase1_plan.md (sequential generalisation test: build on Tata/Care/Niva, then untouched runs on ABHI and two more insurers).

## 2026-11-14 - Phase 1 step 3: Tata rate-chart extractor
- scripts/phase1/parse_rates_tata.py writes data/parsed/rates/tata_medicare_plus.csv (432 rows:
  6 deductible variants x 9 age bands x 8 sum-insured points) and data/parsed/rules/tata_medicare_plus.json
  (tenure, family-floater, employee/group discounts; global cover loading; risk-loading note).
- Tata's own pricing axis is the deductible amount (2/3/5/10/15/20 Lac), each a full age-band x
  sum-insured grid. No column for this in the shared schema, so it goes in plan_or_variant as
  "deductible_2L" etc. Owner confirmed this is fine.
- zone set to "all" for every row: checked all 4 pages of rate_chart.pdf, no zone/geography pricing
  dimension exists for this product. Kept the zone column anyway (rather than dropping it for Tata)
  so all four policies' rate CSVs share one schema, since other insurers do use zones.
- Sanity checks all passed: cell count matches 6x9x8 exactly, no duplicate/empty keys, premium rises
  with age band and with sum insured for every combination (0 violations either way).
- Owner spot-checked 20 cells against the PDF by eye and confirmed they match. Tata rate chart done.

## 2026-11-14 - Phase 1 step 3: Care Classic rate-chart extractor
- scripts/phase1/parse_rates_care.py writes data/parsed/rates/care_classic.csv (700 rows: 7 family
  types x 10 age bands x 10 sum-insured points) and data/parsed/rules/care_classic.json (zonal
  loading, tenure-discount compounding formula, instalment surcharges, 6 named discounts).
- Base rates are for Zone 3 (the base zone); Zone 1/2 are +35%/+20% loadings, not separate grids.
  plan_or_variant set to "base" (owner confirmed).
- Checked the item-3-to-item-5 gap in the discount list by word position, not just text order:
  item 4 is genuinely absent from the source PDF, not an extraction artefact.
- 17 "Optional Benefit" riders (deductible option, OPD care, home care, disease management, etc.)
  sit below the base table and don't fit the age/SI/zone/tenure/family-type schema. Left unparsed
  for Phase 1, names only listed in rules JSON. Owner confirmed base-plan-only scope is fine.
- Sanity checks: cell count matches 7x10x10 exactly, no duplicate/empty keys, premium rises with
  sum insured and with family size for every combination. Premium vs. age band has 10 violations,
  all in family type 1A3C: premium at 61-65 is slightly lower than at 56-60 for every sum-insured
  column (e.g. SI 1L: Rs.15,917 at 56-60 vs Rs.15,812 at 61-65). Cross-checked against word
  positions in the PDF (clean single row, no overlap/duplication) -- this is genuinely what Care's
  own rate chart prints, not a parsing error. Owner confirmed trusting the extracted numbers as-is.
- Owner spot-checked 20 cells against the PDF and confirmed they match. Care Classic rate chart done.

## 2026-11-14 - Phase 1 step 3: Niva Bupa ReAssure rate-chart extractor
- scripts/phase1/parse_rates_reassure.py writes data/parsed/rates/niva_reassure.csv (4,356 unique
  rows: 10 family types x 3 zones x up to 13 age bands x 12 sum-insured points) and
  data/parsed/rules/niva_reassure.json.
- Three source-PDF quirks found and handled, all confirmed by word position (not just text order)
  before trusting them: (1) numbers split by font kerning (e.g. "15,041" -> tokens "1"/"5,041"),
  rejoined; (2) page 1's Zone-1 table has its first row labelled "Zone 1" instead of "00-17" --
  only happens for family type 1A, the one type where 00-17 is actually priced -- fixed into the
  00-17 row; (3) the entire 1A4C block (3 zones) is printed twice, byte-for-byte identical, across
  pages 6-8 -- deduplicated (432 duplicate cells dropped, 0 conflicts).
- Zone convention confirmed same as Care: Zone 1 = costliest/metro, Zone 3 = base/cheapest.
  Premium falls Zone1->Zone2->Zone3 with 0 violations (my first check assumed the opposite
  direction and wrongly flagged 1,452 "violations" -- that was my own check being backwards,
  not a data problem; fixed and reconfirmed at 0).
- Sanity checks: premium rises with sum insured for every combination (0 violations). Premium vs.
  age band has 270 flagged combinations, but all are the identical pattern: age band "60" is
  priced below "56-59" (and still below "61-65") for every family/zone/sum-insured combination,
  270 of 270 -- fully systematic, read as a deliberate insurer pricing tier for exact age 60, not
  an error. Owner confirmed trusting the age-60 dip, the 00-17 relabel and the 1A4C dedup.
- Owner spot-checked 20 cells against the PDF and confirmed they match. ReAssure rate chart done.

## 2026-11-14 - Phase 1 step 3: Niva Aspire rate-chart extractor
- scripts/phase1/parse_rates_aspire.py writes data/parsed/rates/niva_aspire.csv (19,360 unique
  rows: 10 family types x 4 zones x 4 benefit tiers (Gold+/Diamond+/Platinum+/Titanium+) x up to
  13 age bands x 10 sum-insured points) and data/parsed/rules/niva_aspire.json.
- Rate chart's cover page carries two UINs: the base product (NBHHLIP26049V022526) and the Fast
  Forward add-on (NBHHLIA24126V012324). Only the product UIN is used in the rates CSV; the add-on
  UIN is recorded in rules JSON but excluded, per the UIN rule in CLAUDE.md.
- Confirmed the "First Step Towards Health Insurance Discount" note from CLAUDE.md: every page's
  footer says premiums are inclusive of it, but it's never quantified anywhere in the chart --
  recorded as a note, not backed out as a number.
- Aspire has 4 zones (not 3 like Care/ReAssure); city lists for each captured from Annexure 1
  (page 82) into rules JSON.
- Sanity checks: cell count matches exactly, no duplicate keys, premium rises with age band and
  with sum insured (0 violations each), premium falls Zone1->Zone4 (Zone1 = Delhi NCR, priciest --
  same convention as Care/ReAssure, 0 violations), premium rises Gold+<Diamond+<Platinum+<Titanium+
  (0 violations). Cleanest of the four rate charts -- no data-quality quirks beyond what was
  already flagged in docs/phase1_plan.md.
- Owner spot-checked 20 cells against the PDF and confirmed they match. Aspire rate chart done.

## 2026-11-14 - Phase 1 step 4: rules v1 frozen
- All four rate-chart extractors done: tata_medicare_plus (432 cells), care_classic (700 cells),
  niva_reassure (4,356 cells), niva_aspire (19,360 cells) -- 24,848 rate cells total across
  data/parsed/rates/*.csv, plus one rules/<policy_id>.json per policy.
- Verified each rates CSV carries exactly one UIN (TATHLIP21253V022021, CHIHLIP26048V022526,
  NBHHLIP26050V042526, NBHHLIP26049V022526 respectively) -- no cross-UIN mixing.
- Freeze point for rules v1: AFTER step 8 (rate extractors + header stripping + chunkers + tests +
  recall-ceiling check, all on the same four policies). Steps 5-8 are still open for tuning.
  From step 9 on, rules v1 is read-only: the untouched generalisation test (ABHI, then two more
  insurers) runs against it, and ABHI/bench documents are not opened before then.

## 2026-11-14 - Phase 1 step 5: header/footer stripping
- scripts/phase1/strip_headers.py writes data/parsed/stripped/<policy_id>_<doc_type>.jsonl for all
  8 wording/CIS documents (one page per line, with uin as metadata). Rate charts untouched --
  already structured in step 3.
- A repeated-line candidate is only stripped if it's byte-identical every time (ignoring a page
  number sometimes glued onto the front or back of the line with no space -- seen on Care
  Classic's and Tata's footers) or matches "Page N of M" literally. Anything else that only looked
  repetitive after digit-normalising is kept.
- That check mattered: "Section (#)" on Tata's CIS and clause sub-numbers like "3.1.1"/"4.1.10" on
  Care's and Aspire's CIS repeat on >=half the pages by digit-normalised frequency, but are genuine
  row content (policy section references, clause numbers), not footers -- correctly kept, not
  stripped.
- Aspire's CIS keeps its own UIN (NBHHLIP26042V022526, different from the wording's
  NBHHLIP26049V022526) as metadata on its rows, per the existing CLAUDE.md note -- not treated as
  an error.
- Owner spot-checked page 2 of all 8 documents (exact removed lines listed) and confirmed correct.

## 2026-11-14 - Phase 1 step 5 correction: Aspire wording extractor + deterministic recheck
- Found while starting step 6: niva_aspire's wording PDF has a systematic pypdf bug -- words split
  mid-token across a line break (e.g. "Pr eamble" instead of "Preamble", "IMPORT\nANT" instead of
  "IMPORTANT"), confirmed at 164 occurrences across 36 pages. pdfplumber extracts the same pages
  cleanly. Switched that one document (only) to pdfplumber in scripts/phase1/strip_headers.py; the
  other 7 documents stay on pypdf, where it's already clean.
- Added a deterministic verify_stripped() pass to the same script: reloads all 8 jsonl outputs and
  the raw PDFs fresh (not reusing in-memory state) and checks UIN consistency, no page wiped out
  that had real source content (with a size threshold so legitimately blank divider/title pages
  don't false-positive), stripping didn't remove >40% of a document's characters, known CIS content
  markers (clause-number patterns) survived, and -- specific to the Aspire wording fix -- the exact
  known-bad fragments are gone (not just a generic noisy heuristic).
- First run flagged 2 "empty page" cases; checked both against the raw PDF: Care Classic wording
  page 1 is only the UIN footer banner (no other content), Aspire CIS page 11 is a near-blank
  divider page. Both legitimate, not over-stripping. Refined the check accordingly.
- All 8 documents now pass the deterministic recheck. Owner confirmed before moving to step 6.

## 2026-11-15 - Phase 1 step 6: section-tree detector, round 3 of refinements
- Annexure/Schedule/Appendix now detected as their own pass (scripts/phase1/chunk_section_tree.py
  find_annexures), not part of the sequential N+1 walk -- they use their own lettering (Tata:
  "Annexure A"; Care/ReAssure/Aspire: roman numerals I-V) and aren't bold in any of the four
  documents, so no score threshold applies to them, only the keyword+identifier regex match.
  Found and fixed two bugs along the way: the dash-stripping regex missed "I - Title" (space
  before the dash), and the score threshold (meant for the main walk) wrongly rejected these
  non-bold, often long-titled headings entirely.
- Correction: "Section 5" in Tata's wording is NOT absent, reversing the step-5/6 finding logged
  earlier. It's misrendered as "Section s - Claims Procedure and Claims Payment" (digit 5 read as
  letter s), confirmed by reading the content that follows (unmistakably a claims-procedure
  section). Fixed with a narrow, confirmed text correction (chunk_config.py heading_corrections),
  not a loosened regex. Needed the bold-check to search the PDF using the ORIGINAL uncorrected
  text, not the corrected one -- pdfplumber reads the same underlying glyph as "s" too, so
  searching for "5" never found a match and silently lost bold confirmation.
- Added a coverage check: lines seen before any top-level heading is matched are collected, not
  silently dropped. Tata has 68 uncovered lines -- its cover page plus an unlabelled "Preamble"
  with no section number at all (unlike the other three, where Preamble is "1."). The other three
  documents have 0-2 uncovered lines. Flagged, not fixed -- Tata's Preamble isn't part of the
  numbered scheme at all in the source document.
- Garble repair: Care Classic's 20 flagged chunks are single-letter-run corruption ("v i o l e n t"),
  safely repaired by joining runs of 3+ single-CHARACTER tokens (unambiguous -- every token is
  exactly one letter, no word-boundary guessing). All 20 drop below threshold after repair;
  text_raw/text_repaired both kept. Tata's 4 flagged chunks mix fragment lengths ("fo", "ll", "ex")
  and stay text_quality: suspect -- a broader fragment-collapse is applied only to a non-authoritative
  search_text field, never claimed as the correct text.
- Exclusion-code standard-title table: re-verified after stripping a leading dotted-number prefix
  ReAssure's titles still carried (e.g. "6.5. Rest Cure..." -> "Rest Cure..."); now 10 of 18 codes
  cross-verified between care_classic and niva_reassure (down from 11 pre-fix -- the stricter
  comparison caught one coincidental match). 1 code (Excl02) disagrees in wording between the two
  insurers and is correctly excluded, not guessed. 6 codes have no clean source in either document
  (Excl05, 09, 12, 13, 14, 18 -- each missing or still a bare-code fallback in both). 7 codes total
  (6 + the 1 disagreement) are not resolved by the table.
- Column-interleaving rate (parse_comparison.md) tried a fix (broadened marker pattern to catch
  letter-prefixed codes like "B13"), still missed the known Tata bug -- dropped entirely rather
  than kept as a misleading secondary number. Split-word rate alone decides the extractor, now
  logged as rules v1 in parse_comparison.md.
- tests/phase1/test_chunk_quality.py's extractor-stability check now runs on all four wordings:
  niva_reassure and niva_aspire are chunk_id-identical under both extractors; tata_medicare_plus
  and care_classic differ, reported as an *expected* mismatch (the documented garbling case), not
  a silent pass or an unexplained failure.
- Aspire's section-4 title stripped of its trailing period for storage ("Benefits available under
  the policy" -- the scoring fix that accepts it was already correct; this just cleans the stored
  title).

## 2026-11-15 - Phase 1 status (session handoff)
- DONE: steps 1, 3 (four rate extractors; owner confirmed 20 cells per insurer), 5 (stripping + recheck).
  Step 2 was done late, inside step 6 (docs/parse_comparison.md, split-word rate picks the extractor).
- IN PROGRESS: step 6. Section-tree builder (scored headings, exclusion-code nesting, group-scoped
  definitions, occurrence-ordinal chunk ids, garble score, standard exclusion-code title table).
  Trees: Tata 1-6 + Annexure A; Care 1-6 + Annexures I-V; ReAssure 1-8 + Annexures I-III; Aspire 1-6 + Annexures I-II.
  Golden files NOT locked (tests/phase1/golden empty).
- FOUND: chunk_section_tree.build_policy_tree unpacks 2 values from build_subtree, which now returns 3
  (tree, uncovered, skipped), so chunk_quality.py and the tree printer crash. find_unnumbered_headings
  and skip_pages (Tata Preamble / cover) are defined but not wired in. No chunk text is written yet.
- PENDING (owner list, in order): (1) real coverage + chunk_type + chunk counts per node; (2) Tata
  Preamble chunked, cover skipped with a recorded reason; (3) numbering-gap test + per-insurer fix log;
  (4) explain ReAssure flagged chunks 3.1.23 / 3.2.16; (5) account for all 18 exclusion codes;
  (6) pin extractor per document in manifest + structural fallback guard; (7) list Care's 20 repaired
  strings. Then chunk_build.py (writes data/parsed/chunks/<policy_id>.jsonl, <=300 words per chunk,
  deterministic), CIS chunker, reprint trees, STOP before --update-golden.
- Decisions: log.md "freeze point" is after step 8 (one line, cleaned today). No LLM calls, nothing
  deleted, no commits, ABHI untouched until step 9.

## 2026-11-15 - Phase 1 step 6: chunk builder, plumbing fixes, numbering guard
- scripts/phase1/chunk_build.py writes data/parsed/chunks/<policy_id>.jsonl (cap 300 words, split at
  rows or sentence-ending lines, table header repeated, parent_chunk_id on split pieces, deterministic).
  Tests: tests/phase1/test_chunk_build.py (byte-identical across PYTHONHASHSEED and processes; coverage
  identity from the stripped pages; every top-level node has chunks; field/size/page invariants).
- Fixed a crash: build_policy_tree returned 2 values but build_subtree returns 3. build_policy_tree now
  returns a PolicyTree named tuple (pattern, top_walk, tree, uncovered, skipped). The Tata Preamble
  (unnumbered_headings) and skip_pages (cover) are now actually wired in; before this they were config only.
- Per-insurer fix recorded: Tata "Section s" -> "Section 5" (docs/per_insurer_fixes.md lists all fixes).
- New guard scripts/phase1/chunk_guard.py + tests/phase1/test_numbering.py: top-level numbering must be
  contiguous unless config known_gaps = {number: "reason"} declares the gap. First run flagged Care "7." list
  items as a missed section; fixed by applying the heading score (bold, short, capitalised) to the check.

## 2026-11-15 - Phase 1 step 6: items 4-7, findings
- ReAssure's 2 flagged chunks (3.1.23 "c overed event.", 3.2.16 "or the da te of cancellation...") are
  tiny bodies (3 and 12 words) with a mid-word break each; 1 of 3 and 2 of 12 tokens count as fragments, so
  the ratio is noisy at that length. The single-letter repair does not apply (runs of 1 and 2, needs 3+).
  Cause: the definition sentence was consumed as the clause title, leaving a tail as the body.
- Exclusion-code accounting, all 18 codes, current code: 11 verified (01,03,04,06,07,08,10,11,15,16,17) +
  2 disagree (02 real wording difference; 18 "Maternity" vs "Maternity Expenses", a prefix, effectively agrees)
  + 5 without a cross-verified title (05,09,12,13,14) = 18. The earlier "10 + 1 + 6 = 17" line was not
  reconcilable (7 codes were named unresolved, so 11 should have been verified, not 10). 05, 09, 12 have clean
  titles in both ReAssure and Aspire but the table only reads Care + ReAssure; 13 and 14 have no clean title
  anywhere. Fixed along the way: titles like "6.3. 30-day waiting period" kept their numbering prefix
  (the stripper required a capital letter after it).
- Extractor pins moved into manifest.csv (new column `extractor`); chunk_guard.py falls back to the other
  extractor, in memory, when the pinned tree fails the structural guard and records extractor_fallback.
  strip_headers.py now has a pure strip_pages() (output checked byte-identical where extraction agrees).
- FOUND: stored data/parsed/stripped files do not match what the installed pypdf 6.9.1 produces
  (tata wording 24/26 pages differ, reassure wording 20/45, care wording 1, care cis 1). Stored files kept
  (owner checked them). requirements.txt has no pins and omits pdfplumber. Needs an owner decision.
- FOUND: Care's single-letter repair was wrong for multi-word runs. 71 runs in 40 pieces (the "20" was the
  flagged-node count): only 18 rejoin into words seen elsewhere in the corpus; 53 were glued run-ons such as
  "insurancecompany". Repair is now verified-only; 23 Care pieces are flagged suspect instead of "ok".
- CIS chunker: Tata 13 template rows; Care, ReAssure, Aspire have no trustworthy row structure in the text layer
  and are chunked as whole-document pieces (row_structure none). Aspire CIS uin_matches_wording = false.

## 2026-11-15 - Phase 1 step 6: owner decisions applied
- (1) pypdf drift: scanned 16 versions (5.4.0 to 7.1.0) against the stored stripped files; none reproduces all
  four affected documents (6.21.x closest). No other Python install on this machine has pypdf (the 3.10
  environment is gone). Pinned pypdf==6.21.2, pdfplumber==0.11.9, pdfminer.six==20251230 in requirements.txt and
  built .venv (system Python is Homebrew-managed, left alone; run scripts with .venv/bin/python). Regenerated
  data/parsed/stripped (old copies in data/parsed/stripped_v0_unpinned/): tata wording 7 pages and care cis p2
  changed, 6 files identical. The four rate extractors (pdfplumber only) regenerate byte-identical rates and
  rules, so no cell differs. Tata wording is slightly worse under the pin (more glued words).
- (2) Exclusion-title table now uses Care + ReAssure + Aspire, needs 2 of 3 to agree, written alias list in
  chunk_config.py (Maternity Expenses = Maternity). 16 codes; Excl02 accepted 2-of-3 (Care "Specific Waiting
  Period" outvoted); Excl13, Excl14 have no clean title anywhere; no code is a true disagreement.
- (3) Care: displayed text keeps verified-only repairs (18 runs). The 53 others: 44 segmented into words in
  search_text only (corpus frequency + /usr/share/dict/words, sha256 prefix recorded in
  data/parsed/chunks/_build_info.json), 9 refused (cut-off words). A piece that still contains an unverified
  run is always suspect (a test caught 19 pieces that were not).
- (4) Tata cover: issuance paragraph is NOT in the Preamble (similarity 0.03), so page 1 is chunked as front
  matter, flagged suspect (replacement characters). Tata no longer skips any page.
- (5) Titles: wrapped heading lines joined only when bold and the title is visibly unfinished (3 Tata, 1 Care,
  1 Aspire); definition clauses titled by the defined term (63 Care, 67 ReAssure, 46 Aspire), full sentence kept
  in the text; undetected term gives an empty title (1: Care 2.1.35).
- LIMITATION (CIS row labels): only Tata's CIS exposes the 13 IRDAI template rows. Care's text layer emits
  labels out of order (a "Sum Insured" chunk would hold coverage text), ReAssure and Aspire expose 3 titles at
  most. Those three CIS files are chunked without row labels (row_structure = none). Do not use CIS row labels
  as evidence for them.
- STEP 8: recall to be reported separately for answer chunks with text_quality = suspect (quality_reason says why),
  and split by extractor_fallback and source_grade. Noted in docs/phase1_plan.md.

## 2026-11-15 - Phase 1 step 6: pre-golden checks
- Suspect counts (text_quality): care 37/197 (18.8%: 23 garble score + 14 unverified letter-spaced run;
  16 pieces carry a verified repair, 13 of them also suspect), tata 8/112 (7.1%), reassure 1/188 (0.5%),
  aspire 0/140. CIS files are not scored for suspect text.
- Glued-word segmentation into search_text (dictionary + corpus checked; original token kept, pieces
  appended; inflection guard; short pieces must occur in the corpus): tokens touched tata 32, care 0,
  reassure 1, aspire 4. Displayed text never changes. CIS search_text not segmented.
- Extractor rule: the documented split-word rate could not be reproduced (code not in the repo; my
  reconstruction disagreed with the documented numbers). New scripts/phase1/extractor_rule.py = structural
  veto, then lowest fragment rate. It gives tata pypdf, care pypdf (pdfplumber vetoed), aspire pdfplumber
  = pins, but REASSURE pdfplumber (0.93 vs 1.42 per 1k; pypdf leaves 11 stray "c" fragments) != pin pypdf.
  Trees are identical either way. Pin NOT changed; owner to decide.
- Clause-level numbering inside Definitions is now tested (tests/phase1/test_clause_numbering.py, gaps need
  known_clause_gaps with a reason; stale declarations fail). Real gaps: tata 1.i missing 4-7 (number printed
  on its own line, titles elsewhere; their text sits inside the 1.i.3 chunk, mislabelled, not lost) and 8
  read after 12; aspire 2.1.5 (source prints "2.1.4.2.1.5." with no text, both extractors agree). care and
  reassure have none. ReAssure "71 to 69": 71 = tree nodes under section 3 = 69 definition clauses + 2 group
  headings (3.1, 3.2); 69 = chunks now (58 before, when 11 definitions had their whole text in the heading line).
- Care page 1 is a graphic cover (logo, "care classic", "Know Your Policy Better" drawn as vectors, no text
  layer); its only text is the UIN banner, stripped in step 5 (UIN kept as metadata). Nothing lost. None of
  the four wordings has a table-of-contents page (no contents heading, no dot leaders, no title-page-number
  lines), so toc=0 is correct.
- README.md and CLAUDE.md now say: run scripts with .venv/bin/python; pinned pypdf 6.21.2, pdfplumber
  0.11.9, pdfminer.six 20251230.

## 2026-11-15 - Phase 1 step 6: final round before the golden files
- Heading-length guard added (chunk_guard.structural_issues + tests/phase1/test_titles.py): no heading over
  20 words, none containing "means". Scan of all four documents found headings carrying body text: ReAssure 10
  (exclusion list items whose whole sentence was the title; 7.2 "Claims Procedure: On the occurrence ..."), Aspire
  15 (benefit descriptions "Lock the Clock: Your age is ...", "Online sessions on Emotional Wellness. Can be ...",
  exclusion items), Care 0, Tata 0. Fix (chunk_titles.trim_body_titles): the whole line stays in the chunk text;
  the title becomes a short label (the part before the colon, or a short first sentence) or empty
  (title_quality = none). A first version wrongly shortened Care "Optional Benefit : Room Rent and ICU
  Modification"; the colon rule now applies only to headings over 12 words. Chunk counts rose (tata 116,
  reassure 192, aspire 148) because those clauses now have their text in the body.
- Tata definitions 4-7: one time-boxed attempt with column-aware extraction WORKED. Page 3 is a two-column
  page; the pinned extractor read the left column's numbers apart from their titles. Words are now assigned to
  columns by start x (split 215.5; the gap between the columns is 3 pt), footer dropped except a bare page
  number. Declared in extractors.PAGE_OVERRIDES (applied in strip_headers.extract_pages and in the fallback
  path); only Tata wording page 3 changed. Definitions now run 1..39 in order; the Tata known_clause_gaps were
  removed (stale). tests/phase1/test_page_override.py. No chunk needed text_quality "mixed_definitions".
- parse_comparison.md: old split-word numbers marked SUPERSEDED (3 places); regenerated table from
  extractor_rule.py appended. The structural veto now also uses clause-level numbering, which vetoes Aspire
  under pypdf (clause 2.1.6 broken across lines), agreeing with the pin.
- ReAssure pin stays pypdf (owner decision). extractor_rule.py prefers pdfplumber (0.93 vs 1.42 per 1k, trees
  and chunk ids identical); declared in ACCEPTED_DIFFERENCES so the script reports it as accepted.
- docs/known_issues.md written: Care's 37 suspect chunks (ids and reasons), Aspire 2.1.5 source defect, CIS
  row-label limitation, plus smaller items. Tata 4-7 is resolved, so it is in per_insurer_fixes.md instead.

## 2026-11-15 - Phase 1 step 6: Tata wording is an OCR'd scan (owner finding); golden files NOT locked, step 8 NOT started
- Evidence: policy_wording.pdf Producer "Adobe Acrobat (64-bit) 25 Paper Capture Plug-in"; ClearScan-style fonts
  (*Tahoma-7925, *Calibri-Bold-7920) on all 26 pages; full-page image on 22 (pages 5, 15, 17, 18 are ClearScan
  conversions with synthetic vector glyphs, no image). inventory.py now flags per page: OCR producer, ClearScan fonts,
  full-page image (shared rule in scan_detect.py: ocr_page = at least two of the three). Only Tata's wording is
  flagged (26 pages); the other 11 PDFs are native on every page.
- Tools: tesseract 5.5.1 (Homebrew, eng) present; pdftoppm NOT installed and NOT installed by me: pages are
  rendered with pypdfium2 (already a pdfplumber dependency). Pinned pypdfium2==5.15.2, pillow==13.0.0.
- OCR path (scripts/phase1/ocr_pages.py), flagged pages only: 300 dpi render, recursive XY cut through blank pixels
  (column gutter = strictly empty strip; blank horizontal gap >= 28 px otherwise; thresholds measured on Tata: a
  paragraph gap aligned across columns is <= 16 px, a real break above a table/heading >= 33 px), tesseract psm 6 per
  block, left before right, top before bottom. Footer + page number cut on every OCR page (footer text kept for the
  UIN check), the cover's contact block too. Rotated landscape page 25 detected by trying both quarter turns
  (confidence 36 -> 81). Cached in data/parsed/ocr. Mistakes on the way, all fixed: first column cut sliced text
  (a 5% ink tolerance stretched the gutter over number labels); horizontal banding sliced text lines (replaced by
  the XY cut); footer search started at 70% of the page and missed the page number; a cover contact-block rule
  first matched body lines starting "registered ..." (restricted to a real contact block).
- Chunk fields: text_quality "ocr", ocr_engine "tesseract 5.5.1", ocr_mean_conf (word-weighted), ocr_min_line_conf,
  ocr_low_confidence (< 85: 6 of 125 chunks), quality_flags (the old suspect signals).
- Exclusions anchored on the Excl code (chunk_anchor.py); section 3 groups by an ordered heading walk;
  numbered lists inside an exclusion are body text. Result: Excl01-Excl18 each exactly once on the expected page
  (table in tests/phase1/test_tata_ocr.py output), Obesity chunk spans pages 11-12 with all four co-morbidities,
  no chunk holds "Registered Office" or footer text. NOTE: "Medical Exclusions" and "Non-Medical Exclusions" each
  appear TWICE in the document (under Standard and under Specific Exclusions), tested as once per parent.
- Found in the re-check of the other Tata sections on the OCR path: Benefits now B1-B14 (B5 and B8 were missing),
  General Terms 4.1-4.22 (were 10 nodes), Claims 5.1-5.5, Definitions 1.i 1-39 + 1.ii 1-5 (no gaps declared any
  more), Annexure A 5 chunks. Fixes that this needed, all generic: keyword headings need no boldness; a flat clause
  number must be the next expected one in its scope; every exclusion-code node keeps its heading line in the chunk
  text (Excl12 had NO chunk, in any policy, because its statement was its heading); the coverage count uses the
  anchored lines. Removed as obsolete: "Section s" correction, page-3 column override, Tata known_clause_gaps.
- Extractor rule / pins: Tata's text no longer depends on the extractor (test). The pin stays pypdf in manifest.csv.
- Docs: docs/known_issues.md section 0 (new), per_insurer_fixes.md, parse_comparison.md, README.md, CLAUDE.md,
  requirements.txt. Old parse_comparison Tata numbers describe the old text layer.

## 2026-11-15 - Phase 1 step 6 close-out, golden files locked, step 8 file written
- Owner's Tata exclusions check passed. Q1: the report said the other three policies gained one chunk each from the
  Excl12 fix; that was WRONG for Care. Care has 0 exclusion nodes whose whole statement is the heading (all 16 have a
  body or a fallback title that already put the heading in the text), so Care stayed at 197. Gains: Tata Excl12, ReAssure
  6.Excl12, Aspire 5.Excl12.
- Q2: exclusion title table: Excl13 and Excl14 get owner-confirmed titles (chunk_config.EXCL_CONFIRMED_TITLES, kept
  apart from the voted titles, with evidence: Tata p12 + same sentences in ReAssure 6.13/6.14, Aspire 5.1.12). All 18
  codes now have a title, no chunk keeps a bare "ExclNN" title (tested). Found while doing it: in Care, ReAssure and
  Aspire the code can close an item, so some "ExclNN" chunks are only the tail (Care Excl14, ReAssure Excl13/14,
  Aspire Excl13): known_issues section 5, not fixed.
- Independent cross-check (scripts/phase1/crosscheck.py, plain pdfplumber text, word sets, time-boxed): precision per
  chunk and recall per page. Care: 197/197 chunks >= 0.95 (195 at >= 0.99); Aspire 149/149 at >= 0.99; ReAssure 6
  chunks < 0.95, all pypdf mid-word splits (known_issues 6). Page recall >= 0.97 except Care p37 (0.875, a revision
  stamp), after counting headings (clause_id, title) as held and ignoring the UIN banner. Tata: information only.
- The Tata hand sample (data/parsed/crosscheck_tata_sample.md, 20 chunks) exposed a real defect: the five
  lowest-confidence chunks (4.12, 4.15-4.18, pages 17-18) were garbled ("The poiicynoider s equ red at the nception").
  Cause: pages 5, 15, 17, 18 have NO scan image (ClearScan vector glyphs); OCR of the invented glyph shapes is poor while
  the file's own text layer is the real text. Measured per page (share of real words, dictionary): tesseract wins 20 of
  22 image pages, the text layer wins on exactly those four. ocr_pages.arbitrate now uses the text layer (read in the
  XY-cut block order) on pages WITHOUT an image where it is clearly better; chunk field ocr_source = tesseract /
  text_layer / mixed (98 / 23 / 5). Tried and rejected: re-OCR at higher dpi (my first test was invalid: the dpi default
  was bound at definition time); a larger word-gap tolerance for letter-spaced justified lines (did not help; Care's
  verified-only repair + search_text segmentation enabled for Tata instead, 7 chunks still carry such a run, flagged).
- tests/phase1/golden/*_section_tree.txt WRITTEN with --update-golden (owner approved); golden test passes.
- Step 8: eval/gold_ceiling.csv (scripts/phase1/gold_ceiling.py, tests/phase1/test_gold_ceiling.py): 10 non-abstention
  questions (1, 3, 5, 6, 7, 8, 9, 10, 14, 19), 39 fact rows, 21 distinct gold chunks, every quote verified verbatim in its
  chunk. ABHI questions skipped (documents closed until step 9); ReAssure/Aspire appear in no question. Three facts are
  in no wording chunk (Tata deductible options = rate-chart variants; two absences: Tata has no co-payment, no room-rent
  cap). owner_confirmed is blank for the owner. No LLM calls.

## 2026-11-18 - Rules v1: D1 fix (exclusion items closed by their code), chunk files frozen
- Defect (found by the pilot, docs/pilot_chunk_findings.md D1): in Care, ReAssure and Aspire an item whose Excl code
  closes it had its first lines stuck to the previous chunk and only the tail under its own id (orphan tails: Care
  Excl14, ReAssure Excl13 and Excl14, Aspire Excl13; Care Excl12 started with Excl11's tail).
- Fix: Tata's code-anchor merge (chunk_anchor.py) now also runs for these three, in a "minimal" mode: only items whose
  code is not on the line that starts the item are merged into one heading line; every other exclusion line stays as
  extracted. The item marker also accepts dotted numbers ("6.13.", "5.1.12.") and, for the check "this line already
  starts an item", "(i)" and "6.3. 30-day". My first version was too broad (Care Excl01/Excl03 swallowed the heading
  above them, ReAssure/Aspire Excl03 swallowed Excl02's list); caught by diffing every changed chunk before accepting.
- Result: Care 197 -> 199 chunks, ReAssure 193 -> 191, Aspire 149 -> 148, Tata 126 and all CIS files byte-identical.
  Added: Care Excl09 and Excl13 (they never had their own chunk). Removed: ReAssure 6.13, 6.14 and Aspire 5.1.12 (empty
  parents that held the head of Excl13/Excl14). 9 chunks keep their id and change text. Full list: docs/id_changes_v1.md,
  data/parsed/id_changes_v1.csv. Old chunk files kept in data/parsed/chunks_pre_v1. No gold id needed rewriting (none
  of the 39 gold-ceiling facts or 49 pilot rows pointed at a removed id).
- Not fixed, and not a chunking fault: ReAssure 6.Excl16 and 8.20 end mid-sentence because the PDF text layer lacks the
  last printed line of those paragraphs (pypdf, pdfplumber and pdfium agree; checked on the rendered pages). Declared with
  reasons in tests/phase1/test_excl_items.py. Printed text that is missing from the text layer may exist elsewhere in
  ReAssure (and the others); not measured yet. docs/known_issues.md section 7.
- Tests: new tests/phase1/test_excl_items.py (tail_of_item = 0; ends_mid_sentence = 0 except the two declared
  truncations, which must still occur and carry a reason; every exclusion chunk starts at its own item and holds one
  code; minimal-merge unit test). test_excl_and_repair.py updated: Care Excl05/Excl12 now take their title from the
  document, Excl13/Excl14 from the confirmed-title table. Golden trees regenerated for Care, ReAssure, Aspire after
  reviewing the diff (empty parents gone, Excl09/Excl13 added, Excl05/Excl12 titled); Tata golden unchanged.
  chunk_lint ends_mid_sentence rule refined: not for non-final split pieces, not for text ending in a web address.
  All 12 test scripts pass (together about 13 minutes, longest test_chunk_build 212 s).
- Freeze: data/parsed/rules_v1_manifest.json (SHA-256 of scripts/phase1, chunk files, golden trees, requirements.txt);
  `scripts/phase1/freeze_manifest.py --check` verifies it. Gold labels from here on refer to these chunk ids.

## 2026-11-18 - Pilot data superseded by the evidence-set pilot (owner decision)
- The single-chunk pilot (eval/synth_pilot.csv, eval/synth_pilot_validated.csv, eval/spotcheck_10.csv, data/eval/*) is
  SUPERSEDED by the evidence-set pilot (eval/synth_evidence_pilot*.csv, eval/gold_evidence.csv). It stays as the record of what
  was found (docs/pilot_chunk_findings.md) and describes the pre-v1 chunks; do not regenerate it and do not score against it.
  Reason: the owner's spot check (eval/spotcheck_10.csv, 10 rows) marked 5 of 10 as "bad chunk" because the question needs
  several chunks (truncated clause; obesity needs several chunks; TV charge buried in a long list; International Second Opinion
  needs Clause 3.1.4; domiciliary needs the definitions); 4 were ok; 1 keyword query was wrongly rejected by the validator.
- Decision: the two printed-line gaps in ReAssure (6.Excl16, 8.20) are a known limitation (docs/known_issues.md section 7); the
  OCR measurement is skipped; those chunks are "truncated_source" and never evidence.

## 2026-11-18 - Rules v1.1 (index scripts frozen) and owner evidence sets
- Owner spot check of eval/spotcheck_evidence_10.csv: owner and validator differ on the verdict for E18, E19, E02; owner needed more
  chunks than the validator on E03, E09, E11, E01. The validator's needed-set is advisory;
  owner_needed is the gold set (eval/synth_evidence_pilot.csv, columns validator_needed / owner_needed / owner_verdict / evidence_status).
- xref_graph.py: annexure references resolve to the chunk(s) holding the named list ("List I,II,III,IV of Annexure I" -> Aspire
  Annexure I~1..3); annexures not in the corpus get status external_not_in_corpus (Tata Annexure B and the consumables list, both on the
  insurer's website). 115 edges now (106 resolved, 2 unresolved, 5 external law/site, 2 not in corpus). No chunk id changed.
- E02 and E19 marked "depends on missing annexure: not-stated type"; E18 "needs more chunks" with candidates listed for the owner.
- Rules v1.1: data/parsed/rules_v1_1_manifest.json (scripts/index, tests/index, xref_edges.csv, passages.jsonl, hash of the v1 manifest);
  check with scripts/index/freeze_index_manifest.py --check. Rules v1 manifest unchanged and still passes.

## 2026-11-18 - Step 9, ABHI Activ One, rules v1 UNTOUCHED (no fixes made)
- How: scripts/generalise/run_new_insurer.py adds the policy to the frozen modules' CONFIG/SCOPE dicts in memory (generic heading patterns, no
  exclusion-code anchor, no repair, no skip rules); output only under data/parsed_gen/abhi_activone/. Frozen files untouched (both manifests OK
  before). The frozen code refuses an unpinned extractor, so the driver pins pypdf in memory (generic default; chunk_guard may switch).
- Files: 7 PDFs, no scans (0 OCR pages). UIN ADIHLIP24097V012324 on policy_document_max (56 pp), policy_document_generic (55 pp), prospectus
  (26 pp); UIN ADIHLIP27048V022627 on cis_max (7), rate_chart_max (18), rate_chart_nxt (18), rate_chart_vytl (21). Wording and rate chart
  UINs DO NOT MATCH (the version trap, as known). Both wording candidates were run, none chosen.
- Strip: only 1 pattern stripped (the "Product Name ... UIN" line, 1.2% of characters); mid-word-break hits 91 / 96.
- Chunks: 161 per wording file; coverage 99.65% (generic) / 99.25% (max); uncovered lines 13 / 28 (all on page 1: preamble and Key Notes).
- Lint (322 chunks): starts_mid_sentence 20, ends_mid_sentence 5, too_short 5, tail_of_item 0, garble 2, ocr_dropout 34, near_dup 0,
  tokens>256 256, tokens>512 0; empty chunks 0, duplicate ids 0, bad page ranges 0, missing labels 0.
- Rates (no generic rate parser exists; pdfplumber.find_tables + the sanity checks): 195 tables, 11,343 cells; premium rises with age band
  and sum insured in every premium table; 3 non-premium tables (VYTL loading note) fail the checks; 108 of 195 tables have no label text
  directly above them (zone / family not recoverable generically).
- Failures of the generic rules (not fixed): ABHI numbers sections with letters (Section A..E, B.1, D.1.9, E.2.7): 0 chunk ids use a letter
  clause, 65 lettered heading lines not recognised; the numbered definitions list becomes the top level, so 155 of 161 chunks sit under
  "6. Cashless Facility", "Annexure IV" and "Appendix A" (exclusion D.1.9 is chunk 6.Excl09; D.1.18 is under Annexure IV); the page-1
  annexure summary is read as annexure headings; ligature glyphs (fi, fl) in 132 of 161 chunks.
- Owner sample for the untouched run: eval/step9/abhi/sample.csv (15 clauses, 10 rate cells, page images).
- Owner sheet for the untouched ABHI run (eval/step9/abhi/sample.csv): clauses 0 OK, 13 wrong text, 2 wrong structure of 15; rate cells 9 OK,
  1 wrong structure of 10 (item 19: no heading above the table). Step 9 stopped by the owner (deadline): ICICI not run, ABHI not fixed.

## 2026-11-18 - questions_v1 built (no LLM API calls; validator = fresh-context subagents)
- eval/questions_v1.csv: 60 evidence-set questions (15 per policy, anchors by section type: definition 3, benefit 4, exclusion 3, claims 2,
  general terms 3), 8 not-stated (2 per policy), 20 realistic (eval/questions.csv with Activ One MAX replaced by Niva Bupa ReAssure / Aspire). Detail:
  eval/questions_v1_detail.csv; spot-check sheet eval/spotcheck_v1_15.csv (owner columns empty). Scripts: scripts/eval/{build_questions_v1_candidates,
  write_questions_v1,prepare_validator_v1,merge_questions_v1}.py. Validator needed-chunks field is advisory, owner confirms.
- Only 7 of 60 anchors have a content-carrying link (all Care); the graph has 28 such edges, 21 already used by the older pilot or too small.

## 2026-11-18 - owner spot check of questions_v1, steps A-D (no LLM API calls)
- Owner result on eval/spotcheck_v1_15.csv: 9 ok; 5 "bad chunk set / need more chunks" (Q25, Q35, Q40, Q58, Q50); 1 bad question (N06). The owner differs from
  the validator on items 5, 6, 10. Finding: single-chunk evidence sets are too small for the design (53 of 60 were single-chunk).
- A: eval/evidence_candidates_v1.csv (4 candidates per question for the 5: sibling, parent, definition, mention; script build_evidence_candidates_v1.py).
- B: 12 new multi-chunk questions M01-M12 (3 per policy; 4 plain, 4 keyword, 4 close) added to eval/questions_v1.csv as set=multichunk, evidence_status
  unconfirmed. Blind validator: 5 accepted (M01, M02, M07, M09, M11), 7 rejected (M03, M04, M08, M10 natural=2, all keyword; M05, M06, M12 answerable=partly;
  M06 asked for a limit amount the evidence does not state). Validator needs both chunks in M01, M02, M07, M09; only one in M11. Split: a new question
  joins the side of any question that shares its section/chunk; now 80 questions, 50 tune / 30 held out, no section on both sides.
- C: N06 rewritten ("Is Apollo Hospital in Chennai part of the cashless network of Niva Bupa ReAssure?"); nearby chunks of all 8 not-stated questions = BM25 top 3
  (data/eval/not_stated_v1_nearby.csv); re-validated blind: all 8 accepted. evidence_status added to questions_v1.csv (owner_confirmed 9, needs_more_chunks 5, unconfirmed 86).
- D: eval/evidence_confirm_v1.csv (17 rows, owner columns empty). Before-files kept as eval/questions_v1*.before_stepbc.csv. eval/spotcheck_v1_15.csv untouched.

## 2026-11-18 - Phase 2 build (retrieval), no scoring yet, no LLM API calls
- Installed into .venv: sentence-transformers 6.3.0, torch 2.15.0, numpy 2.5.5 (+ deps; requirements_phase2.txt). Pinned extraction stack unchanged (pypdf 6.21.2, pdfplumber 0.11.9, pdfminer.six 20251230).
  The connection was slow (about 100 kB/s), torch was fetched with resumable curl in 3 runs. Model BAAI/bge-small-en-v1.5 downloaded to the Hugging Face cache.
- scripts/retrieval/{bm25,corpus,dense,build_index,search}.py: own BM25 (k1 1.5, b 0.75); dense = bge-small, own tokenizer for counting, 512-token limit,
  passages over it split at index time (400-token windows, 50 overlap; 15 of 1044 passages), exact flat cosine; hybrid = RRF k=60; every query filtered to one policy
  (per-policy index). Variants: parent-title prefix on/off; expansion through content-carrying edges (clause, definition, section_definition, excl_code, annexure;
  from the top 3 results, linked chunks take list slots); parent mapping on/off. No reranker. 24 configs.
- scripts/eval/score_phase2.py written, NOT run on any question set (tests/retrieval/test_phase2.py checks the arithmetic and the guards). Protocol enforced in code:
  tune first; held-out and realistic only with the frozen config, once (eval/phase2_runs.json). Waiting for the owner to confirm evidence (eval/evidence_confirm_v1.csv).

## 2026-11-18 - eval v2, step 1: gold_checked_v1
- Owner results on eval/evidence_confirm_v1.csv: 7 ok, 6 bad question, 4 needed chunk missing. Pivot to v2 (gold = section neighbourhood, independent writer/checker/answerer/judge agents).
- eval/gold_checked_v1.csv: 16 rows (15 answerable, N04 not stated) = the 7 owner-ok rows of the confirm sheet + 9 owner-ok rows of spotcheck_v1_15, with the owner-ticked chunk ids
  (script scripts/eval/build_gold_checked_v1.py). Dropped from scoring: Q25, Q35, M06, M12, Q40, Q58, M03, M04, M08, M10, N06.

## 2026-11-18 - eval v2, steps 2-3: neighbourhoods and questions_v2 (no API calls; all LLM work by fresh Claude Code agents)
- Step 2: eval/neighbourhoods_v2.jsonl, 48 neighbourhoods (12 per policy; definition 2, benefit 4, exclusion 2, claims 2, general/waiting 2), cap 8 chunks, chunks per
  neighbourhood mean 3.15 / max 8 (Tata 2.8/3, Care 3.9/8, ReAssure 3.1/5, Aspire 2.8/4); 2 single-chunk. Split by connected components, 7 tune / 5 held out per policy, no chunk id in both.
  Script scripts/eval/build_neighbourhoods_v2.py. (Fixed on the way: both Niva policies got the id prefix "niva" and overwrote each other's files; ids are now reassure/aspire.)
- Step 3: writer = 1 fresh agent per neighbourhood (48), mechanical rule check (copy <= 4 words, keyword 3-8 words, policy named, support ids inside the neighbourhood):
  4 outputs failed it, 3 regenerated, NB-aspire-07 exempted from MULTI REQUIRED (the writer reported only two unrelated readable clauses). Checker = fresh agents, 4 neighbourhoods per agent
  (deviation from 1 per neighbourhood to save cost; two-stage procedure kept: own answer first, expected answer second). Rejection rule as specified. First pass rejected 17 of 96,
  rewritten once, second pass kept 7 and dropped 10 (2 on the 3-to-8 word rule, 8 natural/self-contained/partly). Not-stated: 12 written, absence check dropped 3, 3 replaced and re-checked.
  Files: eval/questions_v2.csv (98 rows: 86 answerable, 12 not stated), eval/questions_v2_rejected.csv, eval/sanity_v2_15.csv (12 rows so far; calibration rows come in step 5).

## 2026-11-18 - eval v2, step 4: retrieval scoring on tune, config frozen
- 24 configs scored on the tune split (51 answerable questions, 5 not stated); floors: random top-k from the same policy (mean of 200 draws) and bm25|plain|noexp|parent. Chosen by the rule
  "highest support-found@5, then support-found@10" (support ids are writer-declared, not owner-verified): hybrid|prefix|expand|parent = 0.853 / 0.948; the next, hybrid|prefix|noexp|parent, is 0.843 / 0.948 (a difference of one question), so expansion is NOT shown to matter.
- PHASE2 FROZEN CONFIG: hybrid|prefix|expand|parent | sha256 eval/questions_v2.csv 9f962703d07c9f4cd50e6c8ac1befb2c6ea1d01b39d02e0e166392bf7c5def7e | sha256 data/parsed/passages.jsonl 47fc168633b35919178f5ab71e0cd17b0d5fd5a7394afa9cb1e3a1d113719c49
- Held-out (run once, frozen config hybrid|prefix|expand|parent; 35 answerable, 7 not stated): section-hit@5 0.943, @10 0.971; anchor-hit@5 0.571; support-found@5 0.843, @10 0.929 (writer-declared);
  coverage@10 0.502. Floors on held-out: BM25 plain 0.829 / 0.914 / 0.429 / 0.686 / 0.829 / 0.431; random 0.087 / 0.163 / 0.030 / 0.030 / 0.058 / 0.058. gold_checked_v1 held-out (n=8): recall@5 1.0, all-found@5 1.0
  (BM25 plain 0.938 / 0.875). Files: eval/retrieval_v2_results.csv and .md, eval/gold_checked_v1_results_{tune,held_out}.csv, eval/retrieval_v2_runs.json. Script scripts/eval/score_v2.py.

## 2026-11-18 - eval v2, step 5: answer prompt frozen after the tune run (D only, 56 questions)
- tune_D (frozen config hybrid|prefix|expand|parent, top-5 parents, 6 answer agents, 6 judge agents): correct 35, partly 7, wrong 4, rightly-abstained 5, wrongly-abstained 5; leak 0 of 5 not-stated answered.
  Of the 4 "wrong", 3 are answers that add TRUE-looking facts from retrieved chunks outside the neighbourhood (the neighbourhood is not the whole policy); noted as a judge limit, prompt NOT changed.
  Citations: 89 of 89 cited labels exist; all cited chunks inside the neighbourhood for 28 of 54 answers (0.52): retrieval often cites relevant chunks next to the neighbourhood.
- ANSWER PROMPT FROZEN (no change after the tune run): scripts/answer/ANSWER_PROMPT.md sha256 935184d9b6a94127a49dce15f74e5c01ffc6ac8fda3164cf051ff5845b3c50cb ; system A prompt scripts/answer/ANSWER_PROMPT_A.md sha256 189bdbf2e473095562c6a3708e44837349d9b2c1eda4b141abf701f7d180ce9f.
- Held-out runs follow in the order D, C, A (data/agent_io/held_D, held_C, held_A). Judge calibration controls (20 questions x 2) are mixed into the held_D judge batches.
- held_D (frozen retrieval config + frozen prompt; 42 questions; 5 answer agents; 9 judge agents incl. 40 calibration controls): correct 23, partly 6, wrong 4, rightly-abstained 7, wrongly-abstained 2.
  Answerable 35: correct 23, correct+partly 29. Tata (OCR) 12: 8/2/0/2/0; Care 10: 6/1/1/2/0; ReAssure 9: 3/2/1/1/2; Aspire 11: 6/1/2/2/0. Leak 0 of 7. Cited labels that exist 63/63; all cited chunks inside the neighbourhood 27 of 42 (0.64).
  Judge calibration 40 of 40 controls as expected (verbatim -> correct 20/20; swapped wrong answer -> wrong 20/20); easy controls, not a test of subtle partial answers. 3 calibration rows added to eval/sanity_v2_15.csv (15 rows now).
- held_C (naive RAG: bm25|plain|noexp|parent top-5, same frozen prompt; 42 questions): correct 20, partly 7, wrong 2, rightly-abstained 7, wrongly-abstained 6; answerable 35: correct 20, correct+partly 27. Tata 6/3/0/2/1, Care 5/2/0/2/1, ReAssure 4/1/1/1/2,
  Aspire 5/1/1/2/2. Leak 0 of 7. Cited labels exist 56/56; all cited chunks inside the neighbourhood 25 of 41. D vs C: correct 23 vs 20, wrongly-abstained 2 vs 6 (within noise at this n).
- held_A (no passages; system-A prompt sha256 in answers file; 42 questions): correct 0, partly 9, wrong 0, rightly-abstained 7, wrongly-abstained 26. Answerable 35: correct 0, correct+partly 9. Tata 0/4/0/2/6, Care 0/2/0/2/6, ReAssure 0/1/0/1/7, Aspire 0/2/0/2/7.
  Leak 0 of 7. Without retrieval the answerer mostly declined (26 of 35 answerable), so A shows that policy-specific questions cannot be answered without the documents; it does not show hallucination.
- Eval v2 finished: eval/README_eval_v2.md (design, controls, limits, rerun). Files: eval/{questions_v2,questions_v2_rejected,neighbourhoods_v2.jsonl,sanity_v2_15,retrieval_v2_results,answers_v2_agents,judgements_v2_agents}.*; agent files in data/agent_io/.


## Round 2 (tune only), steps 0 to 5
- Step 0: sha256 of passages.jsonl and questions_v2.csv match; rules manifests OK. Step 1: 16 non-good tune_D answers classified by agents: a (retrieval miss) 5, b (incomplete) 6, c 0, d 0, e (judge/gold flaw) 5 -> eval/round2/error_analysis_tune.csv. Step 2: judge v2 (scripts/round2/judge_v2.md) agreement 29/30 on the tune calibration set, invented sentences flagged 4/4 (3 extra unsupported flags on wrong/partly items). Step 3: prompt v2 on tune with v1 retrieval: correct+rightly_abstained 42 -> 44, unsupported 1 -> 1, accepted at the first try. Step 4: cross-encoder rerank rejected (tune support-found@5 0.853 -> 0.859, needs +0.03; ReAssure falls).
PHASE2 FROZEN CONFIG v2: hybrid|prefix|expand|parent + answer_prompt_v2 (no reranker) | sha256 passages 47fc168633b35919178f5ab71e0cd17b0d5fd5a7394afa9cb1e3a1d113719c49 | sha256 questions_v2 9f962703d07c9f4cd50e6c8ac1befb2c6ea1d01b39d02e0e166392bf7c5def7e | sha256 answer_prompt_v2.md 647e54440feaa4feab0f77032df18594fc87ae5ddd08df09b8110c5d49e83196 | sha256 judge_v2.md 61160e23a19bbac6956d4e4337794bf30ea5107bde214cc132d525e0f8feb128 | models: bge-small-en-v1.5; LLM roles by Claude Code sub-agents

- Round 2 step 6: final test set built. eval/questions_v2_final.csv: 65 questions (59 answerable, 6 not-stated), 24 fresh neighbourhoods chunk-disjoint from v2 and each other (3 slots had no candidate and were filled with extra waiting_or_limit anchors; Tata benefit, Care claim, Aspire claim), 1 checker mismatch dropped (final-reassure-03-q2), 3 first-round not-stated questions replaced (answerable in the text). FINAL TEST FROZEN before any run: sha256 questions_v2_final.csv 8af816fdad3a674e08d63634f37f18107d7a89262f753cb30f913c71d8681047 | sha256 neighbourhoods_v2_final.jsonl 3abfd6dd6460eb9e4f4eca533be0c01a8ab29cf399a769e352cbfb71add34ede

- Round 2 final test (run once after the freeze): final_A correct 0 / partly 0 / wrong 0 / rightly_abstained 6 / wrongly_abstained 59; final_C 30/4/1/6/24; final_Dold 32/6/0/6/21; final_Dnew 32/8/0/6/19 (judge v2, 65 questions). Retrieval on final (support-found@5): BM25 0.525, hybrid frozen 0.602, random 0.031. Development test (old held-out, judge v2): D 24/9/0/7/2. Report: eval/round2/REPORT.md. Reranker rejected, stretch questions not done.
PHASE456 STEP 1b DONE: blind agreement 29/35 on fields with blind output (tata 10/10, care 11/12, reassure 4/4, aspire 4/9); 13 of 48 sampled fields have no blind output (agent files never written: tata ayush/domiciliary, reassure 8, aspire 3), left out of denominator; 4 of 6 disagreements are word-vs-digit artifacts (thirty/30, 2 hours), real ones: care no_claim_bonus (blind added optional-cover price), aspire maternity limit/wait. eval/phase456/params_disagreements.csv, params_agreement.json, scripts/params/blind_agreement.py
PHASE456 STEP 2 PROGRESS: scripts/cost/rules_config.py + premium.py written; Tata rate-chart illustrations A/B/C reproduced (5181, 5699, 11140). Next: oop.py, tests/cost, round-trip, cell check.
PHASE456 STEP 2 DONE: scripts/cost/{rules_config,premium,oop,rate_roundtrip,cell_check_prep}.py; tests/cost: premium 32/32, out-of-pocket 35/35, citations 33/33 (67 engine cases, all pass; Tata chart illustrations A/B/C reproduced); rate round-trip: all 24848 CSV cells found in PDF text in column order (tata 432, care 700, reassure 4356, aspire 19360), 22 unmatched PDF rows explained (20 Care rider-table rows, 2 Tata illustration rows) + 36 Reassure duplicate-page rows; agent cell check 9/10 (cell_01 Tata 1 Cr: agent read the 10-lakh column 1573, CSV 3906 verified correct in PDF text, agent unit error). Unresolved by design: Care floater age basis (assumption flag), Reassure room pro-rating formula, Tata room/co-pay, Aspire variant waiting periods.
PHASE456 STEP 3 PROGRESS: scripts/report/{personas,build_reports,check_reports}.py; reports/ P2,P4 x 4 policies + comparison md/html; programmatic checks: chunk ids 167/167, quotes verbatim 322/322, figures 203/203 engine outputs, disclaimer 10/10. Two persona-comparison checker agents launched (data/agent_io/phase456/report_check).
PHASE456 STEP 3 DONE: reports/ P2+P4 x 4 policies + comparison md/html; programmatic checks chunk ids 164/164, quotes 318/318, figures 203/203, disclaimer 10/10; 2 checker agents: 20 flags on 137 statements, 14 fixed, 1 open (reassure renewal parenthetical), 5 false alarms; late extraction miss fixed via data/params/corrections_phase456.json (reassure pre/post hospitalisation 60/180 days).
PHASE456 STEP 4 DONE: eval/phase456/REPORT.md written, eval/README_eval_v2.md section appended.
PHASE456 CLEANUP C1 DONE: 18 not_stated fields audited (frozen BM25/hybrid retriever + whole-policy scan), 5 rows flagged, 2 misses confirmed (reassure pre/post hospitalisation, aspire icu_limit 4.1.18 p14), 4 judgement calls in eval/phase456/not_stated_open.md; audit chunk files hold wording only, no CIS
PHASE456 CLEANUP C2 DONE: reassure renewal_max_age reworded via corrections_phase456.json ('This clause gives no maximum renewal age'; 31-year child entry kept); reports rebuilt, programmatic checks chunk ids 164/164, quotes 318/318, figures 203/203, disclaimer 10/10
PHASE456 CLEANUP C3 DONE: scripts/report/oop_display.py (headline, table cells, sanity value) wired into build_reports.py; non-exact results now read 'Depends on your Policy Schedule: <missing values>. Best case, if none of these limits applies: insurer pays X, you pay Y'; tests/cost/test_display.py 7/7, premium 32/32, oop 35/35, citations 33/33
PHASE456 CLEANUP C4 DONE: checker re-run, flags 20/137 before, 10/108 after (P2 6, P4 4); renewal flag gone; rest same kind as before, not triaged
PHASE456 CLEANUP C5 DONE: REPORT.md cleanup section appended
PHASE456 CLEANUP2 D1 DONE: CIS audit 34 items (not_stated fields + engine unresolved items) over 4 CIS files, 102 rows, 48 loosely flagged, all relevant chunks read; 8 entries added to data/params/corrections_cis_phase456.json (care room/ICU by SI + cashless notice 48h, reassure co-pay NA and deductible NA, aspire room capping info only: CIS UIN differs); tata nothing new (ambulance 3000 and 48h notice already in wording)
PHASE456 CLEANUP2 D2 DONE: oop.py reads CIS values (Care room limit by SI: 1% of SI/day below 5L, Single Private A/C at 5L+, needs room_type; ReAssure co-pay NA and deductible NA); reports merge corrections_cis_phase456.json after wording values, label 'from the CIS summary (wording prevails)' with page, Aspire CIS (other UIN) info only; personas assume Single Private A/C room; tests/cost/test_cis.py 10/10, all other tests pass; report checks chunk ids 170/170, quotes 328/328
PHASE456 CLEANUP2 D3 DONE: tata/care sum_insured_options -> in_table (rate chart pages, corrections_phase456.json; Care CIS list added too); reassure room rent, aspire sub-limits, aspire cashless notice stay not_stated; outcomes in not_stated_open.md
PHASE456 CLEANUP2 D4 DONE: scripts/cost/validate.py (InputError) called by premium() and out_of_pocket(): fractions 0-1, amounts >=0, ages 0-120, days >=0, known policy ids, zones, schedule keys, claim types, Tata variants; tests/cost/test_validation.py 10/10 incl. copay_pct=20 -> clear error
PHASE456 CLEANUP2 D5 DONE: 10 flags triaged in eval/phase456/checker_flags_triage.md: 3 real (ReAssure/Aspire eldest-age note uncited, Care 'priced cell' wording x2) fixed in build_reports.py, 7 artefacts, 0 open; reports rebuilt, checks chunk ids 174/174, quotes 332/332, figures 203/203
PHASE456 CLEANUP2 D6 DONE: docs/known_limitations_phase456.md written (CIS not in index, audit coverage, Aspire CIS UIN, Care CIS assumptions, checker flags)
PHASE456 CLEANUP2 D7 DONE: REPORT.md cleanup 2 section appended
PHASE7 STEP 0 DONE: providers GEMINI_API_KEY set, ANTHROPIC_API_KEY unset, Ollama down; LLM_PROVIDER=claude_cli (bulk alias haiku), JUDGE_PROVIDER=gemini (different family from the Claude answerer); claude_cli smoke call OK. requests, pytest, streamlit installed in .venv (not pinned extraction stack).
PHASE7 STEP 1 DONE: scripts/llm/client.py (generate, chat_with_tools; adapters gemini, anthropic, ollama, claude_cli, fake; cache in data/llm_cache; 429/503 backoff; --max-calls via set_run; usage in eval/phase7/usage.csv); tests/llm 8/8 pass incl. live Gemini smoke (model gemini-3.8-flash; gemini-2.5-flash is closed to new users). claude_cli uses the same subscription allowance as interactive sessions.
PHASE7 STEP 2 DONE: scripts/app/{common,ask}.py and scripts/verify/verifier.py; tests/verify 13/13 incl. planted wrong number and wrong citation; smoke: niva_reassure cataract question answered with citations and Verifier pass (claude_cli sonnet). Streamlit app, review page and dated rules are Step 2b.
PHASE7 STEP 2b PROGRESS: data/rules/dated_rules.json written, rules_config.GST now reads it; cost tests 32/32, 35/35, 10/10, 7/7, 33/33, 10/10 unchanged. App, review page and corrections_to_tests follow.
PHASE7 STEP 5 PROGRESS: scripts/agent/{tools,agent,make_tasks,score_tasks}.py written; eval/phase7/agent_tasks.csv (20 tasks, gold from engine/params); pipeline baseline 17/20 (fails the 3 not-stated tasks); agent run started in background
PHASE7 STEP 2b DONE: scripts/app/{app,assistant,analyzer,corrections_to_tests,answer_prompt_v3}; Streamlit 1.67 launches (HTTP 200, health ok); tests/app 2/2 (three tabs render, corrections -> test rows on temp files); dated_rules.json read by the cost engine and shown in the app footer.
PHASE7 STEP 4 PROGRESS: judge via client (scripts/phase7/judge_llm.py). gemini-3.8-flash/3.5/3.6/3.7 overloaded (503/timeouts); gemini-3.1-flash-lite calibration 21/30, invented flagged 3/4 = below the 27/30 bar; retrying with 3.8-flash
PHASE7 STEP 5 DONE: agent 18/20 strict (20/20 with lenient policy-name match added after seeing 2 name-variant misses), pipeline 17/20 (fails the 3 not-stated tasks); traces in eval/phase7/traces; results eval/phase7/agent_results_*.csv
PHASE7 STEP 3 PROGRESS: tune results (support-found@5 indirect/old): baseline .615/.853, M1 .885/.895, M2 .750/.739, M3 .923/.905, M4 .692/.899 (M4 first run was a no-op bug: parent_chunk_id None for unsplit chunks; fixed in the copied outline.py and rerun). Rule: adopt M1 and M3 pass, M3 best -> chosen M3 HyDE; M2 fails old-tune guard, M4 +0.077 < 0.08.
PHASE7 STEP 3b PROGRESS (resume 2026-11-19 evening): ladder answers complete, R0c/R1/R1a/R2/R3 x 65 in eval/phase7/ladder_runs.jsonl (died once on the Claude session limit, resumed from cache). STEP 4 BLOCKED: Gemini judge (3.8-flash, 3-flash-preview, 3.7-flash) still rate limited/overloaded after 20 backoff tries; 3.1-flash-lite calibrates 21/30 (below the 27/30 bar). Ladder judging, judge agreement/kappa and REPORT.md wait for a working judge.
PHASE7 STEP 4 DONE (2026-11-19): judge = claude_cli haiku (same family as the answerer, judged blind), calibration 30/30 and invented 4/4 (8 false unsupported flags), Sonnet not needed. Hard budget LLM_MAX_CALLS (default 120, count in usage.csv cli_count) added to client; limit errors not retried. Judged R0c/R1/R2/R3/R1a x 65 and D-new 65: agreement with the Claude-agent judge 96.9%, kappa 0.953. 59 of 120 budgeted calls used. Gemini retry optional, old held-out re-judge not done. Report: eval/phase7/REPORT.md
PHASE7 EDIT PASS DONE: REPORT.md ladder relabelled 'final set, seen twice', adoption rule applied (R1 pass, R2 documented exception, R3 and R1a tried), README and CLAUDE.md Phase 7 sections added; no LLM calls

## 2026-11-18 - Rules v2 (copy policy-fit-assistant-v2): F1 lettered sections, F2 definition items, F4 ligatures
- Context: the untouched ABHI run (Step 9 above) showed clauses 0 OK / 13 wrong text / 2 wrong structure of 15; causes F1-F4. Only this copy was edited; ../policy-fit-assistant is untouched.
- F1 (chunk_config, chunk_section_tree): "Section A." headings, lettered clause ids (B.1, D.1.9, E.2.7.1, "C. 10") filed under their own Section; annexure contents lists skipped for the real heading. F2: "N. Term:" items in a Definitions scope become nodes <clause>.def<N>. F4 (new glyphs.py, strip_headers, chunk_guard, chunk_section_tree): U+FB00..FB06 folded to letters.
- Gate after each fix: the four golden trees and all 8 chunk files rebuilt are byte-identical to the original (scripts/generalise/gate_golden.py). New tests/phase1/test_rules_v2.py (24 checks) pass; all other tests/phase1 files exit 0.
- policy_document_max, before -> after: chunks 161 -> 303; more than one definition 30 -> 1; wrong parent 109 -> 8 (metric artefacts, see docs/generalisation_abhi.md); ligatures 134 -> 0; flattened tables 22 -> 25 (F3 not started).
- Known residuals: B.2 items printed before the "B.2" line sit under B.1; definitions without a colon on the first line stay in the previous item; exclusions whose code is on a wrapped later line add an extra node (exclusion-code anchoring not enabled in the generic driver).
- Manifest: data/parsed/rules_v2_manifest.json (scripts/generalise/freeze_v2.py --check). freeze_manifest.py --check (v1) is expected to fail here because scripts changed on purpose. ICICI not run. F3 waits for the owner.

## 2026-11-18 - Rules v2 completed (F3 tables, F5 exclusion anchoring), frozen; ICICI run untouched
- F5: exclusion_code_anchor (minimal) is on in the generic driver; chunk_anchor.py item marker now knows lettered ids ("D.1.13."). ABHI: 9 exclusion nodes that sat under the wrong parent -> 0; leftover D.1.13 / D.1.14 nodes 2 -> 0; D.Excl13 is one node with its real title text.
- F3: scripts/phase1/tables.py (pdfplumber data tables -> table nodes with row-wise lines, cell text removed from prose; layout boxes that print a clause beside its explanation are NOT tables); opt-in per policy (cfg["tables"], set by the generic driver). ABHI policy_document_max flattened-table chunks 22 -> 4 (3 are nested sub-lists, 1 a table chunk), 88 table chunks on 26 pages.
- Gate after F5 and F3: the four golden trees and 8 chunk files byte-identical to ../policy-fit-assistant. test_rules_v2.py (F1-F5, fixtures incl. a hand-made ruled-table PDF) passes; all 14 tests/phase1 files exit 0.
- Frozen: data/parsed/rules_v2_manifest.json (scripts/generalise/freeze_v2.py --check OK). Details and examples: docs/generalisation_abhi.md.
- ICICI Health Shield Inclusive, untouched (no tuning, nothing fixed): one UIN ICIHLIP25045V012425 on all 3 files; 71 chunks, coverage 68.8%, 446 uncovered lines on pp 1-14 because the parts are lowercase-lettered ("a. PREAMBLE:", "b. DEFINITIONS:") which rules v2 does not know; rate chart read as 1 table of 34 cells, flagged (header row taken as data). Sample sheets (seed 7): eval/rules_v2/icici/sample.csv and eval/rules_v2/abhi_activone/sample.csv.

## 2026-11-18 - Rules v3 (F6 lowercase parts, F7 table completeness, F8 front matter) and a chunker-independent word-recall metric
- Owner scores on the v2 sheets: ABHI 10/15 OK (wrong text: 3, 5, 8, 9, 11), ICICI 10/15 OK (wrong text: sheet items 16, 17, 24, 28, 30). New metric scripts/generalise/word_recall.py (page words of the text layer vs the chunks covering the page). Before -> after: ICICI 66.5% -> 99.5%, ABHI 98.7% -> 99.2%; the four build policies unchanged (98.6 / 98.4 / 98.0 / 97.8%).
- F6: "a. PREAMBLE:" style parts (capitals title; letters may skip or restart) are top-level sections "Part a", "Part a-2"; numbered clauses restart inside each part. ICICI coverage 68.8% -> 99.9%, chunks 71 -> 97.
- F7: continuation tables merged into the earlier table chunk (earlier header, per-row pages), merged cells filled down, glyph-artefact repair when matching prose to cells, text-position strategy only for clearly tabular pages (fires on no page of ABHI or ICICI). Check removed_text_check.py: no removed text reappears in a prose chunk (one false match, ordinary sentence).
- F8: 3+ lines before the first heading become a Front matter node (ABHI p1; coverage 99.4% -> 100%).
- Not fixed, documented: text layer printing a block before its heading (ABHI p15, p48), text missing from the layer (ABHI p47), ICICI rate-chart header row (rate extraction untouched by design).
- Gate: four golden trees and 8 chunk files byte-identical to ../policy-fit-assistant; test_rules_v2.py (F1-F8) ALL OK; all 14 tests/phase1 files exit 0. Frozen: data/parsed/rules_v3_manifest.json (freeze_v3.py --check). freeze_v2.py --check is now expected to fail (scripts changed on purpose).
- Regression sheet for the 10 items: eval/rules_v3/regression/sample.csv with page images at 110 dpi.

## 2026-11-18 - Round 4: missing-word breakdown, F9 reading order, same-item sheet, merge package, final manifest
- Step 1: eval/rules_v3/word_recall_breakdown.txt. Missing words of the four build policies: stripped header/footer 0, clause numbers in ids 0.55-1.65%, ligature/hyphen artefacts 0-0.26%, other 0.44-0.60%; content recall 99.40 (Tata), 99.52 (Care), 99.55 (ReAssure), 99.48% (Aspire). No (d) above 1%.
- Step 2 (F9, scripts/phase1/reading_order.py, opt-in per policy, off for the four build policies; run_new_insurer.py --reading-order): ABHI 32 of 56 pages reordered, wrong_parent 12 -> 9, ABHI p15 items iii-v under E.1.2 and p48's six tables under Annexure IV; ICICI only pp 45-46 differ after the strip; word recall unchanged (ABHI 99.2%, ICICI 99.5%), coverage ABHI 100%, ICICI 99.93%. Final outputs: data/parsed_gen/abhi_v4ro, icici_v4ro.
- Step 3: eval/rules_v3/regression/same_item.csv (10 old items, best-matching final chunk, owner columns empty).
- Step 4: scripts/merge/merge_v2_into.sh <target> [--apply] (dry run by default; never touches data/, eval/, or files that exist only in the target; appends the missing log.md entries). Trial in ../policy-fit-assistant-merge-test (a copy of the main repo); the main repo was not touched.
- Final manifest: data/parsed/rules_final_manifest.json (scripts/generalise/freeze_final.py, --check) hashes scripts/phase1, scripts/generalise, scripts/index, tests/phase1 and the chunk files. The v1, v1.1, v2 and v3 manifests (rules_v1_manifest.json, rules_v1_1_manifest.json, rules_v2_manifest.json, rules_v3_manifest.json) are historical: they were true for their own day and their --check commands are expected to fail now that scripts changed on purpose.
- Docs: docs/generalisation_abhi.md (round 4), docs/known_limitations_generalisation.md.
PHASE8 E1 DONE: unfiltered frozen retrieval on 121 questions (56 tune, 65 final): 58.3% of top-5 passages and 47.9% of top-1 from the wrong policy; ReAssure->Aspire 21.3% of passages, Aspire->ReAssure 43.9% (top-1 58.1%); eval/phase8/mixup.csv, mixup_summary.csv
PHASE8 E3 DONE: rate monotonicity over 24,848 cells, 203 groups, 45,195 adjacent pairs: 280 age-band violations, 0 sum-insured violations. 270 are ReAssure (printed "60" row is 10-12% below the "56-59" row in every zone and family type, SI 300000 to 2500000 and partly higher; PDF page 1 text shows the same numbers, so the extraction is faithful and the chart itself is non-monotone); 10 are Care 1A3C zone3 (56-60 to 61-65 falls 105 to 757 Rs, same numbers printed in the PDF). Insurer reason not stated in the documents. eval/phase8/rate_monotonicity.csv
PHASE8 E2 DONE: risk-coverage on D-new final (40 answered of 65) and old held-out D (33 answered of 42), correct-only counts as right. Top retrieval score: final accuracy 0.80 at 100% coverage to 0.87 at 57% and 0.93 at 35% (14 items); held-out 0.73 to 0.83 at 70% then 0.77 at 52% (not monotone). Verifier+cited variant almost flat (38 of 40 pass). Weak signal, small n; eval/phase8/risk_coverage.csv, risk_coverage_items.csv, .png (plot made by scripts/phase8/e2_plot.py with system python3 because the venv has no matplotlib; nothing installed)
PHASE8 E6 DONE (partly): scripts/cost/multiyear.py (multi_year_cost, break_even, single_bill_break_even; premium.py and oop.py untouched), tests/cost/test_multiyear.py 17/17 pass, earlier cost tests unchanged (10, 33, 7, 35, 32, 10), tests/verify+app 21 pass. 3 shortlist tasks with gold in eval/phase8/shortlist_tasks.csv. NOT run through the agent: LLM_MAX_CALLS=0 and the agent has no multi_year/break_even tool yet. Example: P4 Care vs ReAssure 3 years 159,018 vs 215,406 Rs; single-bill break-even 281,940 Rs (20% Care co-pay).
PHASE8 E10 DONE: analyzer REQUIRED table split into compare/terms (no fields) and compare/cost (ages, zone, sum_insured); sub-kind chosen in code from cost_kind; compare_terms routes to the clause pipeline (one cited answer per policy), compare_cost to the agent; tests/app/test_compare_routing.py 5 new tests, tests/app 7 pass. Reported clarify score stays 11/12 (measured before the fix); fixed after the test, not re-scored. Side effect: a bare "Compare X and Y for me" (case 7 of the 12, which asked for the feature and was scored right) no longer asks, because compare_terms needs no fields.
PHASE8 E8 DONE (code lint only; the LLM pass was skipped, LLM_MAX_CALLS=0): scripts/phase8/e8_lint.py flags 21 of 65 final questions (short 6-7 words, keyword-only/no verb, typos, vague list in gold), catching all 3 owner-flagged ids (final-reassure-05-h, final-reassure-04-q2, final-care-06-q2). The lint is a heuristic with false flags (e.g. 'blacklisted' read as a typo) and many typos are intended by the keyword/typo question style. eval/phase8/final_question_lint.csv, excluded_ids.json. Nothing frozen was edited; the published headline stays the full 65.
PHASE8 E9 DONE: eval/phase8/final_tables.csv (scripts/phase8/e9_ladder_tables.py): ladder per rung with Verifier refusals (R0c 3, R1 8, R2 15, R3 15, R1a 9 of 65), LLM calls per question (1.0, 2.0, 3.0, 3.75, 2.0) and seconds per question as logged (8.8, 9.9, 18.9, 7.0, 15.6; R3 is low because cache hits were replayed), plus the same table excluding the 21 lint/flagged ids (44 left) next to the full 65 (headline). Ranking of rungs does not change.
PHASE8 E4, E5, E11: not run, allowance.
PHASE8 E7 DONE: eval/phase8/REPORT.md written.
PHASE8 VERIFIER FIX DONE: refusal review of R1/R2 (eval/phase8/verifier_refusals.md); 5 of 6 read R2 answers were false alarms (quote pairing, column-interleaved text, number word, customer figure) and 1 mostly; verifier.py fixed (old copy kept as verifier_v1_before_fix.py), ask.py and agent.py pass the question, 7 new tests; cached-answer refusals R0c 3->0, R1 8->2, R2 15->2, R3 15->2, R1a 9->3. R2 not above R1, so default unchanged. README and REPORT.md updated.
PHASE8 VERIFIER TIGHTENED: in-order quote rule now skips at most 3 words and never a negation/qualifier (v2 copy kept as verifier_v2_window12.py). Adversarial test (40 injected errors, 10 controls, no LLM): v1 40/40, v2 30/40 (missed all 10 dropped-not), v3 40/40, 0 false alarms on controls. Cached refusals v1/v2/v3: R1 8/2/3, R2 15/2/5. R2 > R1 so default path set to R1 (assistant.py DEFAULT rewrite m3, composer v2; v3 optional); previous code default was rewrite none. 3 new tests in tests/verify/test_adversarial.py, 32 pass in tests/verify+app.
PHASE8 CONSISTENCY PASS: R1 is the default path; the composer (prompt v3, R2) is an optional plain-language mode. This supersedes the 'PHASE7 EDIT PASS' wording above ('R2 documented exception' / R2 as default), which is withdrawn (log is append-only, so the old line stays). Edited: eval/phase7/REPORT.md, eval/phase8/REPORT.md, eval/phase8/verifier_refusals.md, README.md, CLAUDE.md. Limitation added: ReAssure rate chart non-monotone at age 60 as printed (270 of 280 violations).
PHASE8 DEMO: scripts/app/record_demo.py (6 demo questions, composer v3, live assistant) and scripts/app/replay_demo.py (Streamlit replay of eval/phase7/demo_runs.jsonl, "RECORDED RUN" label, no LLM import) written; tests/app/test_replay_demo.py 2 tests pass on a synthetic temp fixture. The 6 live runs were NOT made: LLM_MAX_CALLS=0 in the environment (set by the owner for the Phase 8 session) blocks every call; eval/phase7/demo_runs.jsonl does not exist yet. Run: LLM_MAX_CALLS=40 PYTHONPATH=scripts .venv/bin/python scripts/app/record_demo.py

## 2026-11-19 - Phase 9 item 1: reports for personas P1 and P3
- scripts/report/personas.py: P1 (Ananya, 28, Bengaluru, Rs 10 lakh individual, 7 needs, 1 scenario) and P3 (family of four, Pune, Rs 10 lakh floater and Rs 15 lakh, 7 needs, 2 scenarios) added from eval/personas.md only. build_reports.py: optional persona keys (`na_label`, `extra_sum_insured`), need kinds `si_available_alt` and `children_floater`, extra-premium tables, an "assumed" guard; check_reports.py allows the extra sum insured and its premiums. Code paths for P2 and P4 unchanged.
- Engine limits shown, not guessed: Care has no individual (1A) grid, so P1 Care premium is "not available" with the engine's reason; Care floater age basis is not stated, so P3 Care is "not available" and the eldest-age figure is labelled an assumption. P3 S2 supplies an illustrative eligible room rent of Rs 10,000 a day (stand-in for the Policy Schedule); only Care and Aspire use it, Tata and ReAssure stay unresolved.
- Results: build_reports.py 20 md + 4 html; check_reports.py chunk ids 334/334, quotes 591/591 (both checks), figures 409/409, disclaimers 20/20; the 12 P2/P4 files are byte-identical to before (also pinned by sha256 in tests/report/p2_p4_sha256.json); tests/report/test_personas.py 12/12.
- eval/phase9/report_P1P3_sanity.csv: 8 need and 8 parameter lines (seed 9), verdict columns empty for the owner. Side effects: eval/phase456/report_sanity.csv, report_claims.json, report_summary.json, report_checks.json now include P1 and P3.

## 2026-11-19 - Phase 9 item 2: multi_year_cost and break_even as agent tools
- scripts/agent/tools.py: two tools with strict JSON schemas; invalid input (years 0, no zone/city, unknown zone, unknown policy, extra keys) returns an error; outputs always carry the `assumptions` label. Verifier code untouched (it already accepts figures found in tool outputs). Agent SYSTEM got rule 7 (state the assumptions); MAX_CALLS stays 6. New: scripts/agent/score_shortlist.py, tests/agent/test_multiyear_tools.py (10/10; cost, verifier and app tests still pass).
- Note found while testing: an unknown city is priced as "rest of India" by design (the rate chart says so), it is not an error; the test uses an unknown zone instead.
- Ran the 3 shortlist tasks (6 CLI calls in total, cumulative count 100 -> 106 of 140; cap not hit). Strict result 0/3, reported separately from the 20-task 18/20: short-01 name-match artifact of the scorer, short-02 scorer calls the Verifier without the question (20%, sum insured), short-03 the agent asked for the bill because the task profile has none. See REPORT.md Phase 9. Nothing was re-run to improve a number.

## 2026-11-19 - Phase 9 item 2 follow-up: two scorer faults fixed, short-03b added
- scripts/agent/score_tasks.py: (1) policy names matched through the alias table (app.assistant.ALIASES plus the display name, case-insensitive); the old ad hoc lenient line is gone. (2) the Verifier gets question= built as the live path builds it (question + profile suffix). No task, gold, trace or agent code changed. New scripts/agent/rescore_cached.py (no LLM).
- Re-scored cached traces: 20-task set 20/20 (strict original 18/20; unchanged by this fix), short-01 and short-02 now OK, short-03 still FAIL (task profile had no bill; kept as is). eval/phase9/shortlist_results.csv has strict_original (0/3), after_scorer_fix (post hoc) and notes.
- New task short-03b (short-03 plus the P4 S3 bill, illustrative inputs chosen by the project; same gold) added to eval/phase8/shortlist_tasks.csv, run once (cumulative LLM calls 106 -> 108): OK. Reported separately; ReAssure S3 figure is exact=False in the engine (see short-03 gold note).

## 2026-11-20 - Phase 9 item 3: messy-query test (retrieval only, no judge)
- scripts/phase9/messy_test.py on eval/phase7/messy_queries.csv (20 rows, gold unchanged), support-found@5 via score_v2.question_metrics (same as the tune results). (a) HyDE alone (M3) on the messy text; (b) analyzer rewrites + HyDE: [HyDE text + the analyzer's rewritten queries] fused with RRF k=60 and xref expansion. Definition of (b) is my reading of "analyzer rewrite plus HyDE": it adds no third call per row (a HyDE on the rewrite would have needed 60 calls, over the cap). Routing: the analyzer sees all four policies and must name exactly the gold policy.
- Result: (a) 0.883, (b) 0.833 (b better on 1, worse on 3, same on 16). Routing right 20 of 20. The analyzer does not help retrieval here; the gain comes from HyDE. n=20, differences are 4 questions.
- 40 Haiku calls (cumulative 108 -> 148 of 160). eval/phase9/messy_results.csv.

## 2026-11-20 - Phase 9 item 4: cost benchmark (E4), stopped by the call cap
- scripts/phase9/cost_cases.py: 20 cases, gold from the engine (eval/phase9/cost_cases.json): 6 premium, 14 out-of-pocket (Care 11, Tata 1, ReAssure 2 incl. waiting-period cases). scripts/phase9/cost_benchmark.py runs A (LLM only), C (passages + parameters / rate rows, no engine), E (the Phase 7 agent); exact = within Rs 1; error types labelled by recomputing the engine under each wrong rule (copay on whole bill, no proportionate deduction, waiting ignored, SI cap ignored, whole bill paid, wrong age band, tax added, wrong zone/sum insured, floater as sum).
- Design limits (stated, not hidden): no deductible case, because every deductible needs a Policy Schedule value or leaves Tata's co-payment unresolved (exact=False), so the engine cannot give an exact gold. Aspire and Tata OOP have no exact cases for the same reason.
- Result, all 20: A 8/20 (40%), C 18/20 (90%). E ran only c01-c16 (16/16 exact): LLM_MAX_CALLS=260 stopped c17-c20 (not run, not filled in). Same 16 cases: A 6/16, C 14/16, E 16/16. E is best on these 16 but the lead over C is 2 cases of 16. A's wrong answers: 11 "other" (not matching any wrong rule I computed), 1 waiting-ignored.
- The agent's oop tool has no pre_existing_months / sum_insured_used field; on c11-c13 it worked around this (break_even scenario, or a reduced sum insured) and got the exact figures. The Verifier accepted all 16.
- Files: eval/phase9/cost_benchmark.csv, cost_benchmark_table.md, cost_benchmark_raw.jsonl. To finish: raise LLM_MAX_CALLS and rerun `cost_benchmark.py run --systems E` (resumes at c17).

## 2026-11-20 - Phase 9 item 5: Baseline B (wording pasted into the prompt)
- scripts/phase9/baseline_b.py (new; nothing frozen touched). Tokens printed first: wording ~18.7k (Tata), 37.5k (Care), 29.6k (ReAssure), 21.6k (Aspire); 65 questions ~1.77M estimated (> 1.5M), so the stratified 30-question subset was run (6 not-stated + 6 answerable per policy, difficulty round-robin, seed 9). Measured input tokens per call were higher (mean 46.4k vs 27.2k estimated; claude_cli overhead).
- B answered with prompt v2 rules (client, sonnet), judged by the same Haiku judge (calibration unchanged); A, C, D-old judged anew on the same 30 so all rows share one judge and subset; D-new and ladder rows recomputed from existing Haiku judgements.
- Result (correct / rightly abstained of 6): A 0/6, B 22/2, C 11/5, D-old 12/6, D-new 14/6, R1 20/6. B's 4 not-stated misses are invented extras. B "unsupported" 22 is a judge artefact (whole wording vs 8-chunk neighbourhood), not used as a headline. 7.9 s and ~46k input tokens per question. Label: final set, seen twice, same-family judge, n=30 subset.
- 46 LLM calls (30 answers, 16 judge); cumulative 281 -> 327 of 500. eval/phase9/baseline_b_table.csv. Not run: the other 35 questions.

## 2026-11-25 - Port of the plain-language rewrite and critic from policy-fit-assistant (no new LLM calls)
- New: scripts/app/{critic,rewrite,view}.py, tests/app/test_rewrite.py, test_rewrite_view.py, scripts/phase10/{critic_check,try_rewrite_demos}.py, eval/phase10/{demo_rewrites.jsonl,critic_check.md,critic_check.csv}. app.py and replay_demo.py were MERGED by hand into the submission's versions (the conversation layer and the softened Verifier wording are kept); assistant.py copied (it differed only in the rewrite hook). Originals backed up to RAG/_removed_from_submission/2026-11-25_port_originals/.
- One critic: scripts/app/critic.py. The submission's tests/verify/test_critic.py and conftest.py had been written for a sentence-level `critique()` in scripts/verify/critic.py that was never built (collection errors); they now test critic_check with a scripted fake model. The two known-miss tests in test_verifier.py use the same fake: wiring only, the real model was not run on those two answers.
- eval/phase9/followup_live.txt: torch / HF Hub / "Loading weights" noise removed, conversation lines unchanged. README template: Follow-ups line, "Rewrite and critic" subsection, hand-checked sample.

## 2026-11-25 - Tasks B, E, repair loop (handoff v2); stopped by the Claude usage limit
- B done: cost benchmark system E re-run with HyDE clause search (26 of 26 clause searches used HyDE): E 18/20 (was 20/20, plain search); both new misses (c12, c13) are among the 4 tool-gap cases; 16/16 on the rest. Old files in _removed_from_submission/2026-11-25_BE_originals. README 4.4 and docs/results_page.html updated.
- E NOT finished: scripts/eval/repeat_runs.py written (client.set_salt added, tests/llm/test_salt.py); usage limit hit after 2 of 30 questions of run 2. README 4.2 says so and gives the paired test on the stored run only (p = 0.69, CI includes 0).
- Repair loop: code and 15 unit tests done (scripts/app/repair.py, flag `repair` off by default, label "repaired" in view.py); scripts/phase10/repair_check.py written, NOT run: no measurement on the 15 tune refusals, no README row.
- Diagram swapped to docs/architecture_final.png (old Mermaid kept in review/). Calls: count 346 -> 464 (cap was 626).
- UPDATE (same day, after the limit reset): E finished with 3 runs x 2 systems x 30 questions (calls 464 -> 621 of cap 626; judge batches of 10 for runs 2 and 3). Final 26/27/27 of 30 (mean 88.9%), whole wording 24/23/25 (80.0%); paired bootstrap 95% CI -4.4 to +23.3 points, McNemar p 0.69/0.29/0.69: not distinguishable from noise. README 4.2 updated (generated from eval/repeat/summary.json). The repair-loop measurement was still NOT run (5 calls left; it needs about 30).
