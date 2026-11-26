# Design change v1: from "one chunk = one answer" to evidence sets

Date 2026-11-18. No LLM API calls, no commits, no deletions. Chunk ids from Part B are unchanged (Part A changed 3 removed and
2 added ids, see `docs/id_changes_v1.md`). Part B adds index-time structures and evidence-set gold next to the chunks.

## Why
The owner's spot check of the first pilot (`eval/spotcheck_10.csv`): 5 of 10 questions were "bad chunk" because the answer
needs several chunks (a truncated clause; obesity needs several chunks; the TV charge buried in a long list; International
Second Opinion needs Clause 3.1.4; domiciliary needs the definitions); 4 were ok; 1 keyword query was wrongly rejected by the
validator. So the unit to retrieve and to score is an **evidence set**, not a chunk.

## Part A: D1 fix and freeze of rules v1 (done earlier today, summary)
Exclusion items whose code closes the item are one chunk now (Care 197 to 199, ReAssure 193 to 191, Aspire 149 to 148; Tata
and all CIS files byte-identical). Tests pass (12 scripts, about 13 minutes in total). `tail_of_item` is zero;
`ends_mid_sentence` is zero except two declared source truncations (ReAssure 6.Excl16 and 8.20: the printed last line is not in the PDF
text layer). Decision today: both are a **known limitation** (`docs/known_issues.md` section 7), the OCR measurement of the rest is
skipped, and both get `text_quality = truncated_source` in `passages.jsonl` and are never evidence. Freeze:
`data/parsed/rules_v1_manifest.json`, checked with `scripts/phase1/freeze_manifest.py --check`.

## B1 Cross-reference graph (`scripts/index/xref_graph.py`)
Patterns: Clause N.N.N (with sub-items), Section N / N.N / (N), Definition N.N.N, benefit B7, Annexure X, Excl codes; resolved to
chunk ids inside the same policy; external laws and websites separated. Output `data/parsed/xref_edges.csv` (+ columns ref_type, method,
note) and `data/parsed/xref_report.md`.

| | edges | resolved | unresolved | external |
|---|---|---|---|---|
| Tata | 15 | 12 | 0 | 3 |
| Care | 25 | 24 | 0 | 1 |
| ReAssure | 62 | 59 | 2 | 1 |
| Aspire | 10 | 9 | 0 | 1 |
| all | 112 | 104 | 2 | 6 |

Unresolved rate 2% of 106 internal references (both are ReAssure sections that have no chunk of their own). By type: section 66,
clause 21, annexure 15, benefit 6, definition 3, section_definition 1 (heuristic, by title). Known cases present: Care International
Second Opinion (3.2.6) to Clause 3.1.4 (`3.1.4~1`); Tata domiciliary (2.B6) to Section 1 and to the definition `1.i.14`.
**Caveat:** this measures the resolver, not recall. Pointers in plain words ("as described under Second Opinion") are not found.

## B2 Passages (`scripts/index/passages.py`)
664 chunks become **1044 passages**: 592 whole, 396 item passages, 56 intro passages; 72 chunks are split (Tata 71 item passages, Care 147,
ReAssure 123, Aspire 55). A chunk is split only if it has a run of 4 or more consecutive top-level markers, the list is not conjunctive
("all the below conditions", items ending in "and") and items average 8 words or more. Conjunctive lists (Aspire obesity,
the hospital criteria in Care, Tata and Aspire) stay whole. Care's TV charge is its own passage:
`care_classic:wording:4.2~3#2` ("Specific Exclusions: 16. Personal comfort and convenience items ... T.V."), separate from the nuclear item `#4`.
Tests: every passage has exactly one valid parent; worst parent coverage 1.000. 22 of the 396 item passages could not be aligned
inside the parent's repaired `search_text` and use their own text (`search_text_source`).

## B3 Evidence gold and the evidence-set pilot
`eval/gold_evidence.csv` (script `scripts/eval/build_gold_evidence.py`, from `gold_ceiling.csv`, which is unchanged): 15 rows
(question x policy); sets of 1 chunk 4, 2 chunks 7, 3 chunks 1, 4 chunks 2, 6 chunks 1; **7 of 15 rows have more than one role**
(core, condition, definition). Two rows have a fact with no chunk at all (Tata deductible options live in the rate chart; Tata has no
stated co-pay).

Pilot: 20 anchors (seed 42; Tata 5, Care 5, ReAssure 6, Aspire 4, because Aspire had only 4 candidates), set = anchor + referenced
chunks (2 to 4 chunks), split 12 tune / 8 held-out with shared chunks on one side. `eval/synth_evidence_pilot.csv`: 10 plain, 7 close,
3 keyword questions; no question copies more than 4 consecutive words from any chunk of its set (mean content overlap: close 0.60,
keyword 0.58, plain 0.33).

## B4 Blind validation (fresh subagent, saw only question + chunks, chunk order shuffled)
`eval/synth_evidence_pilot_validated.csv`: answerable yes 19, partly 1; question states its answer 0 (3 keyword rows n/a);
naturalness 4 for 15 rows, 3 for 5. **Rejected: 1** (E15, the Niva Bupa ReAssure accident documents: garbled list, the heading of the
documents for permanent disability is missing from the text).

The important number is the minimal subset the validator says is needed:
- **10 of 20 questions are answerable from ONE chunk** (the anchor); 10 need exactly two. Only 6 of 20 sets need every chunk of the set.
- Of the 28 chunks that the graph added next to the anchors, **10 (36%) were needed**. By policy: Tata 1 of 6 (4 of 5 sets answerable from the anchor), Care 5 of 10 (0 of 5), ReAssure 3 of 8 (3 of 6), Aspire 1 of 4 (3 of 4).
- By style: all 3 keyword questions, 3 of 7 close and 4 of 10 plain are answerable from one chunk.
- Pattern (small numbers): a linked chunk is needed when it carries content (a definition, the rule behind "(vii)", a list of documents, a limit);
  it is not needed when the reference only states a precondition ("the main claim must be admissible under B1", "claim accepted under Section 4.1").

`eval/spotcheck_evidence_10.csv` is ready for the owner; the owner columns are empty. Deviation from the request: only **1** row was
rejected, so the sheet has 1 rejected + 9 accepted (seed 42) instead of 4 + 6. It shows the validator's needed-chunk subset next to each set,
which is the part to check (do you agree that the anchor alone is enough?).

## Surprises
1. **Stale numbers inside the insurers' own documents.** Aspire says "Clause 2.1.37 for Reasonable and Customary Charges" (in 4.1.20, 4.1.21.1 and 5.2.6) but the definition is 2.1.39; 2.1.37 is Post-hospitalization Medical Expenses. A resolver that trusts numbers links the wrong chunk (it did, in my first run). Fix: when a reference names its target, compare the name with the target's title and re-route by name if exactly one chunk matches (3 re-routed, listed in the report). ReAssure's introduction says "Section 8 (Claim process & requirements)" while claims are Section 7: flagged, not re-routed. Care says "Clause 4.1 (14) under Permanent Exclusions" while the permanent exclusions are 4.2: that target was a 2-word heading and was dropped.
2. **Graph precision is low where it looks high.** 112 edges are not 112 useful links: 15 point to annexure lists, 66 are "Section N" pointers, many only name a precondition. Expanding every retrieval with all neighbours would add mostly noise (36% needed in this sample).
3. **My questions did not force the combination in half the sets.** The brief was to write a question that REQUIRES the combined information; the validator says 10 of mine do not. I should treat this as writer error as much as graph error (both may be true); the sets themselves are not wrong. Not fixed (files outside the request).
4. **Three more false-edge bugs found while reading the sets**, all fixed and covered by tests: "Excl 5.2.3" read as exclusion code Excl05; the "external law" lookahead crossed a semicolon; "treatment" counted as a distinctive title word (linked Tata domiciliary to "Unproven treatment").
5. **Sub-item references land in the wrong piece**: "Clause 3.1.1(vii)" points at the heading in piece `~4`, but the room-rent rule sits in `~5` (the heading is partly letter-spaced). The pilot takes the next piece too when a clause was located by its item (E07); this is a heuristic.
6. The sample is small and the validator is the same model family as the writer; the owner spot-check is what calibrates it.

## What this means for Phase 2 (proposal, not built)
- Index passages; retrieve passages; map to the parent chunk for the answer.
- Evidence recall at k = share of a question's evidence chunks found (and "all found"), scored on `eval/gold_evidence.csv`, not recall of one chunk.
- Expansion by cross-reference only for content-carrying edge types (definition, clause with sub-item, section_definition), not for benefit-precondition edges; test this on the held-out sets (8 sets now; too few, plan 30 or more).
- Never use `truncated_source` chunks as evidence.

## Rules for evidence sets (added after the owner's spot check of `eval/spotcheck_evidence_10.csv`)
1. **The validator's needed-set is advisory; the owner confirms it.** The blind validator is the same model family as the writer. In the
   spot check the owner needed more chunks than the validator on 4 of 10 items (E03, E09, E11, E01) and disagreed
   on the verdict for 3 (E18, E19, E02). The gold needed-set of a question is `owner_needed`; `validator_needed` is kept only for comparison
   (columns in `eval/synth_evidence_pilot.csv`).
2. **Question writers must not assume facts the evidence does not state.** Example (E02): the question asked about "outpatient" use of
   consumables, but the benefit text says "during the period of hospitalization"; the evidence cannot answer an outpatient question.
   Every fact in a question has to be stated in, or be directly derivable from, the evidence set; otherwise the item belongs to the
   "not stated" type, with its own expected answer ("the document does not say").
3. An evidence set that depends on a document outside the corpus (Tata's consumables list is on the insurer's website) is marked
   `depends on missing annexure: not-stated type`; the graph writes such edges with status `external_not_in_corpus`.

## B6 follow-up (annexure edges, owner sets)
- Annexure edges per policy now (`data/parsed/xref_report.md`): Tata 3 (1 to a chunk, 2 `external_not_in_corpus`), Care 4 (4), ReAssure 5 (5),
  Aspire 6 (6). A reference such as "List I,II,III,IV of Annexure I" links the pieces that hold those lists (Aspire `Annexure I~1..3`),
  and Tata's scan-garbled "Annexure | - List |" is read as Annexure I.
- `eval/synth_evidence_pilot.csv` has the new columns `validator_needed`, `owner_needed`, `owner_verdict`, `evidence_status`,
  `owner_candidates` (script `scripts/eval/apply_owner_evidence.py`). `eval/gold_evidence.csv` is unchanged: it holds the 15 gold-ceiling questions, none of which is a spot-check item.
- Rules v1.1 manifest: `data/parsed/rules_v1_1_manifest.json` (`scripts/index/freeze_index_manifest.py --check`).

## Files
New: `scripts/index/{xref_graph,passages}.py`, `scripts/eval/{build_gold_evidence,select_evidence_anchors,evidence_overlap,merge_evidence_validation}.py`,
`tests/index/{test_xref_graph,test_passages,test_evidence}.py`, `data/parsed/{xref_edges.csv,xref_report.md,passages.jsonl}`,
`data/eval/{evidence_anchors,evidence_overlap}.csv`, `eval/{gold_evidence,synth_evidence_pilot,synth_evidence_pilot_validated,spotcheck_evidence_10}.csv`.
Edited: `docs/known_issues.md` (section 7), `log.md` (superseded line). Untouched: `data/eval/*` (old pilot), old pilot CSVs, `eval/gold_ceiling.csv`, all chunk files.
Reproduce: `.venv/bin/python scripts/index/xref_graph.py; .venv/bin/python scripts/index/passages.py; .venv/bin/python scripts/eval/build_gold_evidence.py;`
then the three tests in `tests/index/`.
