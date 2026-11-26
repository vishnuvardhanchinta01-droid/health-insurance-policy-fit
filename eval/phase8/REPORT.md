# Phase 8 extras report

Decision support on public documents; not insurance advice. Run on 2026-11-19 with LLM_MAX_CALLS=0 (no LLM calls at all). Run: E1, E2, E3, E6 (code part), E8 (code lint only), E9, E10. **Not run, allowance: E4, E5, E11.**

## 1. Cross-policy mix-up (E1) - eval/phase8/mixup.csv, mixup_summary.csv
Frozen retrieval (hybrid|prefix|expand|parent, top 5) WITHOUT the policy filter, 121 questions (56 tune, 65 final). BM25 idf is global here (not per policy).
- Share of top-5 passages from the wrong policy: 58.3% (353 of 605). Tune 63.6%, final 53.8%.
- Top-1 passage from the wrong policy: 47.9% (58 of 121).
- Per question policy (wrong top-5 share / top-1 wrong): Tata 53.1% / 21.9%, Care 64.3% / 57.1%, ReAssure 49.3% / 50.0%, Aspire 67.1% / 64.5%.
- ReAssure vs Aspire (both Niva Bupa): ReAssure questions get Aspire passages 21.3% of the time (top-1 13.3%); Aspire questions get ReAssure passages 43.9% (top-1 58.1%).
- Reading: the policy filter is doing real work; without it the policies are not separable by text alone. The Niva Bupa pair is mixed up in one direction mostly (Aspire to ReAssure).

## 2. Risk-coverage (E2) - eval/phase8/risk_coverage.csv, risk_coverage_items.csv, risk_coverage.png
Population = answers the system gave (D-new final: 40 of 65; old held-out D: 33 of 42). Correct = right; partly and wrong = errors. Confidence 1 = top fused RRF retrieval score; confidence 2 = 10 x Verifier pass + number of cited retrieved chunks. Thresholds = deciles; ties make several thresholds identical.
| final, confidence 1 | coverage | accuracy |
|---|---|---|
| all answered | 1.00 | 0.80 |
| | 0.90 | 0.83 |
| | 0.70 | 0.86 |
| | 0.575 | 0.87 |
| | 0.35 | 0.93 (14 items) |
Old held-out, confidence 1: 1.00 -> 0.73, 0.82 -> 0.78, 0.70 -> 0.83, 0.52 -> 0.77 (not monotone). Confidence 2: nearly flat (38 of 40 answers pass the Verifier; accuracy 0.80 to 0.82 until 20% coverage, then 0.875 on 8 items; held-out has no spread at all).
**Verdict:** a weak, noisy signal. The retrieval-score curve rises a little on the final set and is not monotone on held-out; with 33-40 answers a one-item change moves accuracy 2-3 points. Not a reliable abstention rule. Confidence 2 is useless because the Verifier almost always passes.

## 3. Rate-table monotonicity (E3) - eval/phase8/rate_monotonicity.csv
24,848 cells, 203 groups (policy, variant, zone, family, tenure), 45,195 adjacent pairs. **280 violations: 280 along age band, 0 along sum insured.**
- 270 ReAssure: the printed "60" row is 10-12% below the "56-59" row in every zone and family type (e.g. 1A zone 1, SI 5 lakh: 38,771 then 34,119), then 61-65 jumps. The PDF text shows the same numbers, so the extraction is faithful and the chart itself is non-monotone. The documents give no reason (not stated); treat as a chart quirk, do not smooth it.
- 10 Care: family type 1A3C, zone 3, 56-60 then 61-65 falls by Rs 105 to 757 for SI 1 to 25 lakh (e.g. 15,917 then 15,812 at 1 lakh). Same numbers printed in the PDF. Reason not stated.
- Tata and Aspire: no violation inside any variant.

## 4. Cost benchmark (E4)
**Not run, allowance.** (Needs LLM calls.)

## 5. Baseline B (E5) next to A, C, D-old, D-new
**Not run, allowance.** Existing numbers, full 65, correct + rightly abstained (agent judge): A 6, C 36, D-old 38, D-new 38; ladder rungs (Haiku judge, final set seen twice) R1 54, R2 55. Table with both populations: eval/phase8/final_tables.csv.

## 6. Multi-year and break-even (E6)
scripts/cost/multiyear.py: multi_year_cost, break_even, single_bill_break_even (premium.py and oop.py untouched). tests/cost/test_multiyear.py **17/17 pass**; all earlier cost tests unchanged (10, 33, 7, 35, 32, 10 pass), tests/verify and tests/app pass. tests/llm: 9 of 10 pass with the budget env unset (the live Gemini smoke test not run); with LLM_MAX_CALLS=0 four of them fail only because the budget is zero.
Example (P4, ages 62 and 60, Delhi, 10 lakh, 3 years, assumptions: chart unchanged, one year older each year, annual renewal, Care floater priced by the eldest member): Care Classic Rs 159,018 against ReAssure Rs 215,406. Care has a 20% age co-payment, so the single-bill break-even is Rs 281,940 = (215,406 - 159,018) / 0.2 (found by bisection on the engine, equals the formula). 3 shortlist tasks with gold: eval/phase8/shortlist_tasks.csv. **Not run through the agent** (no LLM; the agent also has no multi_year / break_even tool yet).

## 7. Final-set quality (E8) and ladder leftovers (E9)
E8 lint (code only, LLM pass skipped): **21 of 65 flagged** (eval/phase8/final_question_lint.csv): short/keyword-only/typo/vague-list. All 3 owner-flagged ids are caught (the 3 are inside the 21). The lint is heuristic, has false flags, and many typos are the intended keyword-typo style.
Headline = full 65. Excluding the 21 (44 left), correct + rightly abstained: R0c 36/65 vs 26/44; R1 54/65 (83%) vs 38/44 (86%); R2 55/65 (85%) vs 40/44 (91%); R3 54/65 vs 40/44; R1a 46/65 vs 33/44; Round-2 D-new 38/65 (58%) vs 28/44 (64%). Rung order unchanged. Not dropped from any published result.
E9 per rung (full 65): Verifier refusals R0c 3, R1 8, R2 15, R3 15, R1a 9; LLM calls per question 1.0, 2.0, 3.0, 3.75, 2.0; seconds per question as logged 8.8, 9.9, 18.9, 7.0, 15.6 (R3 low because cached replays were logged). R2's 15 refusals were reviewed afterwards (section 10).

## 8. Compare-intent fix (E10)
REQUIRED table split into compare/terms (no fields) and compare/cost (ages, zone, sum insured); the sub-kind is chosen in code from cost_kind; compare_terms goes to the clause pipeline, compare_cost to the agent. 5 new tests (tests/app/test_compare_routing.py), tests/app 7 pass. Clarifying test stays **11/12 (measured before the fix); fixed after the test, not re-scored.** Side effect: a bare "Compare X and Y for me" (one of the 12 cases, scored right before) no longer asks which feature, because compare_terms needs no fields.

## 9. Skipped or changed
E4, E5, E11: not run, allowance. E8: no LLM pass. E6: agent run of the 3 shortlist tasks not done. E2 PNG made with the system python3 (the venv has no matplotlib; nothing was installed).

## 10. Verifier refusals reviewed and fixed (follow-up)
Full write-up: eval/phase8/verifier_refusals.md. Of the 15 R2 and 8 R1 refusals, reasons were (a) 0, (b) quote not verbatim R2 13 answers / R1 5, (c) figure not found R2 2 / R1 3. Six R2 answers read: 5 false alarms and 1 mostly false (quote pairing shifted by a short quoted word, column-interleaved text layer, number word "fifteen", figure typed by the customer). Verifier fixed (quote pairing, in-order window match, NFKC/slash spacing, number words, "N lakh" without a sign, customer figures), 7 new tests, 27 tests in tests/verify and tests/app pass. Refusals before -> after on cached answers: R0c 3 -> 0, R1 8 -> 2, R2 15 -> 2, R3 15 -> 2, R1a 9 -> 3. The two remaining R1 refusals are correct (the model did arithmetic). R2 no longer has more refusals than R1, (this tie was superseded: see the tightened-rule section, where R2 has more refusals than R1, so R1 is the default and the composer an optional plain-language mode). The headline ladder table (judge verdicts) is unchanged.

## Verifier (rule designed after seeing final-set refusals; catch rate measured on injected errors)
The Verifier refuses an answer if a citation was not retrieved, a quote is not in a retrieved chunk, or a rupee, percentage or day figure is not in the tool outputs, retrieved text or the customer's question. Three versions were compared on 40 injected errors (10 each: drop a "not", change a number, swap a word for its opposite, swap in a sentence from another policy's chunk) built from 92 verified quotes in cached correct answers, plus 10 unmodified controls (scripts/phase8/adversarial_verifier.py, no LLM, cases in eval/phase8/adversarial_cases.csv, tests in tests/verify/test_adversarial.py):

| Verifier | caught of 40 | dropped "not" | false alarms on 10 controls |
|---|---|---|---|
| v1 before fix (strict substring) | 40 | 10/10 | 0 |
| v2 (in-order words within a 12-word window) | 30 | **0/10** | 0 |
| v3 tightened (current): skips of at most 3 words, never over not/no/never/nor/except/unless/only/excluding/other | 40 | 10/10 | 0 |

The 12-word rule let a dropped "not" through; it was designed on the final-set refusals and is not independent evidence. Caveats: 40 hand-built injections, one error each, only quotes (not figures in prose); catch rate is a measured number on these cases, not a guarantee. Refusals on the 65 cached answers per rung, v1 / v2 / v3: R0c 3/0/0, R1 8/2/3, R2 15/2/5, R3 15/2/5, R1a 9/3/5. The tightened rule gives back some false alarms (Tata column-interleaved text and an Annexure table row, remaining 5 R2 refusals mostly those). Because R2 (5) now has more refusals than R1 (3), R1 (HyDE retrieval, composer v2) is the default path in scripts/app/assistant.py and the composer v3 is an optional flag. Note: before this change the code default was rewrite "none" (no HyDE), not R1; no live_config.json existed.

## Phase 9
- Item 1 (reports for P1 and P3, code only): 8 new policy reports and 2 comparisons (md and html). Checker: chunk ids 334/334, quotes 591/591, figures 409/409, disclaimers 20/20. P2 and P4 reports byte-identical before and after. `tests/report/test_personas.py` 12/12. Where the engine cannot price a profile (Care individual cover; Care floater age basis) the report prints "not available" and the reason. Owner check sheet: `eval/phase9/report_P1P3_sanity.csv` (verdicts not yet filled in). Bills and P3's illustrative room-rent limit are project inputs, not document facts.
- Item 2 (agent multi-year and break-even tools): `multi_year_cost` and `break_even` (scripts/cost/multiyear.py) are registered in scripts/agent/tools.py with strict schemas (`additionalProperties: false`), invalid input returns `{"error": ...}`, and every output (also not_stated) carries the `assumptions` label. Verifier unchanged: it already reads figures from tool outputs, test 8/9 confirm it accepts these and still refuses others. Call limit stays 6. Agent SYSTEM text got one rule (state the assumptions); the answer prompt v2 is untouched. `tests/agent/test_multiyear_tools.py` 10/10 (Care 159,018, ReAssure 215,406, break-even Rs 281,940).
- Item 2 run, 3 tasks of eval/phase8/shortlist_tasks.csv, scored with the same programmatic scorer as the 20 tasks (report separately; the earlier 20-task result 18/20 strict is not mixed in): **0/3 strict**. Results: `eval/phase9/shortlist_results.csv`, traces `eval/phase7/traces/short-0{1,2,3}.json`.
  - short-01: both totals (159018, 215406) and the tool correct; fails only `wrong_policy_named` (scorer wants "Care Classic (Care Health)", the answer says "Care Classic"). A name-match artifact, counted as a failure.
  - short-02: 281,940 correct from `break_even`; fails `unsupported_figure` because the scorer calls the Verifier without the question, so the user's "20%" and the profile's sum insured count as unsupported. The agent's own Verifier (which sees the question) passed.
  - short-03: genuine failure. The agent replied "ASK: bill items and days in hospital for S3"; the task names persona scenario S3 but its profile holds no bill items, so the agent could not know them. No tool was called. Needs a task with the bill in the profile (not changed here: gold is frozen).
  - Numbers-only view (not the scored result): short-01 and short-02 numbers match gold, short-03 does not. Tool-call counts 2, 1, 0.
- Item 3, messy-query test (20 messy queries, support-found@5, retrieval only, no judge; `eval/phase9/messy_results.csv`, `scripts/phase9/messy_test.py`): (a) HyDE alone **0.900**, (b) analyzer rewrites + HyDE fused **0.850** (better on 1, worse on 3, same on 16; rescored from the cached calls after the retrieval scoring fix of 20 Nov, piece ids now match parents; first reported as 0.883 and 0.833, care-05-q1 was the only question that changed); the analyzer names the right policy on **20 of 20**. The analyzer does not help retrieval; it is used for routing and missing-field questions, the retrieval gain comes from HyDE. Small n (4 differing questions); (b) is fusion of the HyDE text with the analyzer rewrites, not a HyDE on the rewrite (that would have needed 60 calls). 40 Haiku calls.

### Phase 9, item 4: cost benchmark (E4)
20 engine-gold cases (6 premium, 14 out-of-pocket); exact within Rs 1. A (LLM only) 8/20; C (passages + parameters, no engine) 18/20; E (agent + engine) 16/16 on c01-c16, c17-c20 NOT run (call cap 260). Same 16 cases: A 6, C 14, E 16. A's errors were mostly figures matching no single wrong rule; C's 2 errors likewise. Not covered: deductible cases (no exact gold without Policy Schedule values). Small n; E's lead over C is 2 of 16. Details: eval/phase9/cost_benchmark.csv, log.md.

### Phase 9, item 5: Baseline B (wording pasted into the prompt)
**Label: 30-question subset of the final set, seen twice, same-family judge (Haiku, judge_v2 prompt, batches of 8, calibration 30/30 as in the ladder).** Not comparable with the 65-question ladder table.
- Tokens (chars/4 estimate, wording chunks of one policy with chunk ids): Tata ~18.7k, Care ~37.5k, ReAssure ~29.6k, Aspire ~21.6k. Estimate for 65 questions ~1.77M input tokens, above the 1.5M limit, so a subset was run: all 6 not-stated + 6 answerable per policy, round-robin over difficulty groups, seed 9 (`eval/phase9/baseline_b_subset.json`). Measured claude_cli input tokens were higher than the estimate (mean 46.4k per call against 27.2k estimated; the CLI adds its own context), which would put 65 questions near 3M.
- Per question (B): ~46.4k input tokens measured, ~0.7k output tokens, 7.9 s. Ladder R1 for comparison: 2 calls, 9.9 s on the full 65 (eval/phase8/final_tables.csv).
- Same 30 questions, Haiku verdicts (A, C, D-old judged anew on the subset; D-new and R rungs taken from the ladder judgements):

| system | correct | partly | wrong | rightly abstained (of 6) | wrongly abstained | unsupported flag |
|---|---|---|---|---|---|---|
| A (LLM only) | 0 | 0 | 0 | 6 | 24 | 0 |
| **B (wording pasted)** | 22 | 1 | 5 | 2 | 0 | 22 |
| C (naive RAG) | 11 | 3 | 2 | 5 | 9 | 3 |
| D-old | 12 | 4 | 0 | 6 | 8 | 0 |
| D-new | 14 | 3 | 0 | 6 | 7 | 2 |
| R0c | 14 | 1 | 3 | 5 | 7 | 3 |
| R1 (HyDE, default) | 20 | 3 | 1 | 6 | 0 | 0 |
| R2 | 20 | 2 | 2 | 6 | 0 | 0 |
| R3 | 20 | 2 | 2 | 6 | 0 | 1 |
| R1a | 16 | 3 | 2 | 6 | 3 | 1 |

- Reading: B answers more than the plain RAG rungs (22 correct, 0 wrongly abstained) but R1 is level with it (20 correct, 1 wrong) and gets all 6 not-stated cases right; B got only 2 of 6 not-stated right (4 answers invented extra rules or deadlines). Correct + rightly abstained: B 24, R1 26 of 30. The difference is 2 questions: within noise.
- The B "unsupported" count (22) is **not** a fair number: the judge compares with the 8-chunk neighbourhood and B quotes from the whole wording, so true statements outside the neighbourhood are flagged. Read it as an upper bound; A, C and D rows have retrieved passages the judge sees, B has none ("none" is passed). Not re-judged and not tuned.
- Limits: B has chunk ids and page markers (needed for prompt v2 rule 4), wording only (no CIS), one run, n=30, same-family judge, A's 24 wrong abstentions come from its prompt (no documents).
- Files: eval/phase9/baseline_b_table.csv, baseline_b_answers.csv, baseline_b_judgements.csv, baseline_b_runs.jsonl; scripts/phase9/baseline_b.py. 16 judge calls and 30 answer calls (cumulative 281 -> 327 of 500).
