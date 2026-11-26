# Pilot chunk findings (defect hunt + 30-chunk pilot)

Scope: wording chunks of the four build policies (665 chunks). ABHI and every bench file stayed closed. No API calls, no
commits, no deletions, nothing fixed. Files written: `scripts/eval/{chunk_lint,sample_chunks,question_overlap,merge_validation}.py`,
`data/eval/{chunk_lint.csv,chunk_lint_summary.txt,chunk_clusters.csv,sample_chunks.csv,question_overlap.csv}`,
`eval/{synth_pilot.csv,synth_pilot_validated.csv,spotcheck_10.csv}`. Only existing file touched: step 0 changed the *notes* of
`eval/gold_ceiling.csv` (through `scripts/phase1/gold_ceiling.py`; other columns identical to the backup).

## 0. Tata CIS and rate chart (step 0)
| term | Tata wording | Tata CIS (chunks and raw pdf) | rate chart |
|---|---|---|---|
| co-pay | no chunk | row 8 iii defines Co-Payment and lists only "Optional Cover: Global Cover: Up to Sum Insured"; row 12 says generically "all limits, sub limits, co-payments, deductibles as per the policy contract" | none |
| room rent | definition only (1.i.37) | not mentioned at all | none |
| sub-limit | ambulance Rs 3000 per hospitalisation (2.B8) | row 8 ii: Ambulance Rs 3000; dental up to Sum Insured | none |
| deductible | "as specified in the Policy Schedule" | "As specified in Section No. 4 of this document" | six tables: **2, 3, 5, 10, 15, 20 Lac** (p1: 2, 3; p2: 5, 10, 15; p3: 20) |

Consequence: "Tata has no co-pay" is "no percentage co-pay stated anywhere", but no document says "none". An "absent" question
about it stays an owner decision (as you said).

## 1. Lint of the whole corpus (step 1)
Counts of flagged chunks (a chunk can carry several flags; CIS chunks are not linted):

| flag | tata | care | reassure | aspire | all |
|---|---|---|---|---|---|
| starts_mid_sentence | 5 | 7 | 4 | 5 | 21 |
| starts_list_marker | 37 | 52 | 24 | 15 | 128 |
| ends_mid_sentence | 1 | 1 | 5 | 2 | 9 |
| too_short (<15 words) | 5 | 6 | 16 | 11 | 38 |
| too_long (>300) | 0 | 0 | 0 | 0 | 0 |
| tail_of_item | 0 | 1 | 2 | 1 | 4 |
| garble (suspect or score >= 0.15) | 6 | 37 | 1 | 0 | 44 |
| ocr_dropout (3+ rare non-words; added by me) | 12 | 8 | 15 | 7 | 42 |
| near_dup (trigram Jaccard >= 0.8, same policy) | 0 | 0 | 4 | 0 | 4 |
| est. tokens > 256 | 15 | 48 | 29 | 21 | 113 |
| est. tokens > 512 | 0 | 0 | 0 | 0 | 0 |
| any content flag (token flags excluded) | 53 | 85 | 56 | 37 | 231 of 665 |

Two changes I made while building it, so you can defend them: (a) a lowercase roman marker such as `i.` is a list marker, not a
mid-sentence start (it had inflated that flag from 103 to 21); (b) I added `ocr_dropout` because the garble score misses
OCR letter dropouts (Tata 4.18: "load ng", "appicable"). `ocr_dropout` skips Annexure sections (place names are non-words).
`starts_list_marker` (128) and `too_short` (38) are noisy by nature: most are legitimate list items and short definitions.

## 2. Sample and split (step 2)
30 chunks, seed 42 (per policy 8/8/7/7; 12 flagged, 18 unflagged; 12 with numbers or periods; 10 OCR or suspect; 5 split pieces;
4 unflagged chunks above 256 tokens; the four tail-of-item chunks; 29 distinct (policy, page) pairs). Split 18 tune / 12 held-out,
decided before any question existed, in groups: same policy and section, plus clusters of equivalent text. Cross-policy
equivalence is large: **179 pairs at Jaccard >= 0.8** (standard IRDAI wording), and 10 of the 30 sampled chunks have an
equivalent elsewhere. Weakness to know: the split is balanced overall but not per policy (ReAssure 6 tune / 1 held-out), because
whole sections move together. Corpus-wide clusters are in `data/eval/chunk_clusters.csv` for the full question set.

## 3. Defects, with counts, examples and proposed fixes
"Systematic" = 3 or more chunks, or a core clause type.

| # | defect | evidence | class | proposed fix | size |
|---|---|---|---|---|---|
| D1 | **Exclusion item split at its code**: the code closes the item, so the item's tail becomes an orphan chunk, the previous chunk is cut, or the next chunk starts with the wrong item's tail | 4 orphan tails: `care_classic:wording:4.Excl14` (text "care procedure (Code- Excl14)"), `niva_reassure:wording:6.Excl13`, `6.Excl14` ("(Code-Excl14)" only), `niva_aspire:wording:5.Excl13`. Cut neighbours: `care_classic:wording:4.Excl11` ends "...addictive condition and", `niva_reassure:wording:6.Excl16` ends "Unproven treatments are". Wrong start: `care_classic:wording:4.Excl12` begins "consequences thereof. (Code- Excl12)" (Care Excl11's tail) | **systematic** (core clause type: exclusions, 3 of 4 policies; same cause as known_issues section 5) | when an item's code is at its end, assign the lines before the code to that item; test: every `ExclNN` chunk has its title in its text and ends with a full sentence | 0.5 to 1 day; chunk ids may change, so golden files and gold labels must be regenerated: do it BEFORE the full question set |
| D2 | Capital I read as lowercase l ("lf", "ln", "lnsurance", "lndia") in non-OCR PDFs | 11 chunks: Aspire 6 (6.1.5, 6.1.6~1, 6.1.7, 6.1.8 ...), Care 3 (5.1.3, 5.1.9, 5.1.13), ReAssure 2 (8.8, 8.30) | **systematic** | normalise in `search_text` only; keep `text` as extracted | 1 to 2 hours |
| D3 | OCR letter dropouts in Tata's wording | Tata 4.18 ("r sk loading", "appicable", "medica"); `ocr_dropout` 12 Tata chunks, garble 6 | **systematic but known** (Tata is a scan) | do not repair `text`; add a dictionary-corrected `search_text` for single-letter gaps; keep the "do not quote OCR chunk unchecked" rule | 2 to 3 hours |
| D4 | Letter-spaced words ("m e m o r y") | Care 37 chunks "suspect" (14 more keep an unverified run); example `care_classic:wording:2.2.12` | **systematic but known** (known_issues) | effect on BM25 unmeasured; measure in the retriever miss analysis before spending time | decide after Phase 2 |
| D5 | Two-column or table text interleaved | `niva_aspire:wording:6.1.9` (two columns merged line by line), `niva_aspire:wording:Annexure I~2` (three-column table), `niva_reassure:wording:5.4~2` (CPI table inside a clause) | **systematic** (3 found; 32 table chunks in the corpus are exposed) | not a chunking bug; test retrieval on these first; if they fail, re-extract those pages with column-aware text | 1 day if needed |
| D6 | Definition chunk without its headword | `care_classic:wording:2.1.18` starts "means any institution..." (the word "Hospital" is only in the title) | one-off here (only 1 chunk starts with "means"), but check if the indexer embeds `header_text` | embed `header_text + text`; no chunker change | 0 to 1 hour |
| D7 | Near-identical sibling clauses | `niva_reassure:wording:5.3~1/~2` (Safeguard) vs `5.4~1/~2` (Safeguard+), Jaccard 0.93 to 0.94 | one-off (4 chunks, one policy) | none; the question must name the variant, gold is the named one, equivalents are recorded | 0 |
| D8 | Same concept in two places inside one policy (Definitions and Exclusions) | the lint **cannot see it**: the nearest same-policy neighbour of almost every chunk is below Jaccard 0.5 (619 of 665 below 0.3) | open | only the miss analysis can find it; allow multiple gold chunks per question | with step 7 |
| D9 | Thin chunks | Tata `3` and `5` (section intros), `niva_reassure:wording:8.29` (9 words) | one-off | keep; write questions only where the chunk has a fact | 0 |

## 4. Did the lint predict failures?
Chunk-level, 30 sampled chunks. "Problem" = I wrote SKIP or the validator said answerable is not "yes". "Real chunk defect" is my
judgement after reading each case (5 chunks: the four orphan tails and ReAssure Excl16).

| | chunks | problem | real chunk defect |
|---|---|---|---|
| flagged (any content flag) | 12 | 7 | 5 |
| unflagged | 18 | 4 | 0 |

Per flag, in this sample: `tail_of_item` 4 of 4 real defects; `ends_mid_sentence` 1 of 1 (Excl16); `garble` (3 chunks: Tata 4.18, Care 2.2.12, Care 4.2~3) 0 failures, the validator read through the garbling; `starts_list_marker` (4 chunks) 0 real defects.
The unflagged problems were not chunk defects: Tata `5` (thin intro, SKIP), Tata 2.B6 (the chunk refers to Section 1 for conditions: "partly"), ReAssure 3.2.4 (my pair question, see below), Aspire 5.Excl06 (my plain scenario question needs facts outside the chunk).
Reading: the specific flags (`tail_of_item`, `ends_mid_sentence`) predict real defects; the broad ones (`starts_list_marker`, `garble`, `too_short`) do not. With 30 chunks this is a small-sample signal, not a rate. In the whole corpus the specific flags give a short, reviewable list: 4 + 9, of which about 6 are real (the other ends are address lists in annexures).

## 5. Token length (256 and 512)
Estimate = words x 1.35 (no tokenizer installed; none installed). Median 85 tokens, 90th percentile 347, maximum 405
(a 300-word chunk). **Above 256: 113 chunks (17%; Tata 15, Care 48, ReAssure 29, Aspire 21). Above 512: none.**
Of the 113, about 80 are split pieces (~n) and about 32 are whole clauses or lists. Header text adds about 14 words (18 tokens) on average, so the real
figure is a bit higher; numbers, OCR garbling and legal terms tokenise worse than the 1.35 rule, so treat the estimate as +/- 25%.
Handling at index time is enough: if the embedder truncates at 256, split those 113 chunks into windows of at most 256 tokens
(about 112 extra index entries, 10% overlap), each carrying the parent `chunk_id`, and score recall on the parent. The chunker, the
golden files and the gold labels stay untouched. If the chosen embedder takes 512, nothing is needed. So: pick the embedder first, count with its real tokenizer.

## 6. Question builder results
49 rows in `eval/synth_pilot.csv`: 41 single questions, 3 pair questions, 5 SKIP. Forms: scenario 17, direct 16, yes/no 8,
keyword 3; 6 of 44 with typos (14%). Ten chunks have both a close and a plain version.

Dropped (SKIP) and why: `tata:5` (section intro, no fact); four orphan tails (D1: `care:4.Excl14`, `reassure:6.Excl13`, `6.Excl14`,
`aspire:5.Excl13`: no usable text). Reworded once: one close question copied six consecutive words ("for a preventive health
check-up"); after rewording, no question shares a run above 4 words (script check, `data/eval/question_overlap.csv`).

| style | n | mean longest shared run | mean content-word overlap | validator answerable = yes | mean naturalness |
|---|---|---|---|---|---|
| close | 34 | 1.85 | 0.49 | 29 (85%) | 3.6 |
| plain | 10 | 1.50 | 0.24 | 9 (90%) | 4.9 |

Plain questions use half the vocabulary of the chunk (0.24 against 0.49) and read as natural (4.9); that gap is the one to look at when the retriever is scored by style.

Validator (a separate subagent, saw only the question and the chunk text with its section title, never the notes): answerable yes 38, partly 5, no 1; question states its own answer 1; 9 rejected rows:
- Q26 and Q27, ReAssure Excl16: truncated text (a real chunk defect; Q27 was written as a deliberate probe and the validator caught it). 
- Q04, Tata 2.B6: conditions are in Section 1 (chunk cross-reference). Not a chunk fault; a multi-chunk fact.
- Q32 (ReAssure 8.29): "transfer" against "assigned"; Q38 (Aspire Excl06): a scenario that needs facts outside the chunk. Writer errors.
- Q43 (pair, ReAssure): the link from "break in policy" to "Safeguard+ not renewed" is my inference. Q42 and Q44 (pairs) naturalness 2. **All three pairs read as artificial; 2 of 3 failed.** Keep pair questions for the real multi-chunk set only where the question really needs both.
- Q14 (keyword): the keyword list contained the answer terms ("alcohol drugs included"), naturalness 2.

"Identical clause elsewhere": the validator said yes for 14 of 44, but only 5 of those 14 have a Jaccard >= 0.8 equivalent in our four
policies; the validator also said no/unsure for 4 chunks that do have one. Use the script clusters, not the validator, for equivalence.

## 7. What this means for the plan
1. Fix D1 (and add its test) before the full question set: it changes chunk ids in exclusion clauses, which are core clauses. It is the only defect that made chunks unusable; everything else is index-time or retrieval-time.
2. D2 and D3 are index-time (`search_text`) work, 3 to 5 hours together, no id changes.
3. Settle the embedder, then count real tokens; split at index time if needed (section 5).
4. Weak points of this pilot: 30 chunks and 44 questions; one writer and one validator from the same model family (shared blind spots); the validator saw the section title, which makes questions easier to match than they will be for a real retriever; the sample split is not balanced per policy.
5. For your 10-row spot check use `eval/spotcheck_10.csv` (4 rejected, 6 accepted, mixed order, seed 42). Fill the last two columns; the validator's own verdict is shown so you can judge it. If you disagree with more than 2 of 10, the validator is not trustworthy and the accepted set needs a human pass.
