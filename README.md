# Health Insurance Policy-Fit

**Verified RAG for Indian health insurance: answers cite the exact policy clause, premiums are computed in code, and anything it can't verify is held back.**

**At a glance**

- Four real policies (Tata AIG, Care, two Niva Bupa plans): 12 public documents parsed, OCR'd where scanned, and chunked at clause level.
- Hybrid BM25 + embedding retrieval with HyDE: Hit@5 0.983 and MRR@5 0.884 on the 59 answerable final-set questions.
- 83% answer accuracy on the 65-question final set, against 57% for an improved RAG baseline. It also abstains correctly on all 6 unanswerable questions.
- A plain-code Verifier checks citations, verbatim quotes and every figure. It caught 40 of 40 planted errors with no false flags on 10 controls (the rule was tuned on these error types; see 4.5).
- A cost engine and tool-calling agent get 20 of 20 rupee figures exact, against 8 of 20 for an LLM alone (a development-set figure; see 4.4).

Reads real health-insurance policy wordings and rate charts, answers a question with the exact clause or says "not stated", and prices a person's profile in rupees with plain code instead of model arithmetic. It is measured against plain-LLM and RAG baselines on the same questions.

This is decision support on public documents, not insurance advice. All personas are synthetic. Demo script: `docs/DEMO_SCRIPT.md`. All results on one page, with charts: `docs/results_page.html` (open it in a browser).

## 1. Quick start

Replay six recorded questions (no key, no network; the screen says RECORDED RUN):

    PYTHONPATH=scripts .venv/bin/streamlit run scripts/app/replay_demo.py

Live app (needs an LLM provider, see `scripts/llm/client.py`; the example uses a local Claude login):

    LLM_PROVIDER=claude_cli LLM_MAX_CALLS=<current count + 70> PYTHONPATH=scripts .venv/bin/streamlit run scripts/app/app.py

`LLM_MAX_CALLS` is a safety cap on uncached model calls. The running count is kept in `eval/phase7/usage.csv` (it holds the calls made during development), so set the cap above that count (`wc -l eval/phase7/usage.csv`), or the app stops with `BudgetReached` on the first question. A live answer takes about 10 s for a clause question and about 40 s for a four-policy question; the rewrite and critic add a few seconds.

Tests, one command (no LLM calls, no network):

    .venv/bin/python -m pytest -q                  # everything, about 10 minutes
    .venv/bin/python -m pytest -q -m "not slow"    # skips the parsing regression tests in tests/phase1, about 1 minute

The older script-style tests (cost engine, indexes, persona reports) run inside this command through `tests/test_scripts.py`. The one live-provider smoke test in `tests/llm` is skipped unless `PFA_LIVE_TESTS=1` and a key are set.

## 2. How it works

Four policies, each with one set of documents that show the same UIN (wording, customer information sheet, rate chart): Tata AIG MediCare Plus, Care Classic, Niva Bupa ReAssure and Niva Bupa Aspire. Two are from one insurer on purpose, to test policy mix-ups. The wordings are split into clause-level chunks tagged with policy, section and page (Tata's scanned wording is re-read with OCR and labelled).

![Architecture: question to answer screen. Blue boxes call a language model, white boxes are plain code, dashed red boxes are safe fallbacks.](docs/architecture_final.png)

1. **Analyzer.** One LLM call works out the question type, rewrites the query, lists missing profile fields and suggests follow-ups.
   **Follow-up questions** (`scripts/app/conversation.py`): the app keeps the last 5 turns. For a follow-up, the same Analyzer call sees the last 3 turns and also returns the message rewritten as a standalone question ("what about Aspire?" becomes a full question about Aspire). Code carries the last policy forward when a follow-up names none, and carries the facts the customer has typed (ages, city, sum insured, bill), with the form always winning. A reply to a clarifying question is read by code, and the original question is then answered, with no second Analyzer call.
2. **Retrieval.** Hybrid BM25 plus embedding search (rank fusion) over one policy's chunks, with chunk titles and cross-reference expansion. The default path first writes a hypothetical answer (HyDE) and searches with it.
3. **Agent and tools.** Cost, fit and comparison questions go to an agent that may make at most six calls to plain-code tools over the verified rate tables: premium by age band, sum insured, zone, tenure and family type; out-of-pocket; multi-year cost; break-even. Its clause search uses the same HyDE retrieval as clause questions (since 24 Nov). The cost benchmark in 4.4 was re-run with it on 25 Nov; the earlier 20-task agent runs in `eval/phase7` used the plain hybrid search and were not re-run.
4. **Composer.** The model writes the answer from the retrieved passages and tool results and must cite chunk ids, or say "not stated". An optional plain-language composer prompt exists (a different thing from the rewrite below).
5. **Verifier.** Plain code checks that every cited chunk was retrieved, that quoted text is verbatim, that each rupee, percentage, day, month or year figure appears in the chunk its sentence cites (or in a tool result), and that an answer built from passages cites at least one of them. It does not check that the cited passage actually supports the sentence: a right figure attached to the wrong benefit, or an unquoted paraphrase that reverses a clause, can still pass. Anything it cannot confirm goes to a review queue instead of the user.

### Rewrite and critic (optional, off for every evaluation)

After the Verifier has passed an answer, the app can show a plain-language version of it (`scripts/app/rewrite.py`, `scripts/app/critic.py`). Refs become [1], [2]; the text answers only what was asked, then "Also relevant" and "What to check yourself"; "Show sources" lists policy, clause title, page and the exact quote, and "Show exact wording" shows the original verified answer. The rewrite is shown only if all of these hold, otherwise the verified original is shown:

- every line carries a ref and every ref exists;
- the Verifier's figure check passes on the rewrite against only the cited passages, and every rupee, percentage, day, month, year, hour and week figure of the original (outside its quoted clause lines) is still there and none is new (the rewrite gate checks months, years, hours and weeks itself);
- a critic call (Claude Haiku, one call) names no problem: unsupported claim, changed meaning, dropped condition, wrong reference, off-question.

A "not stated" answer is not rewritten; it lists the closest clauses found (titles and pages of the top retrieved passages, no model call).

Critic check on tune answers (`eval/phase10/critic_check.md`, `scripts/phase10/critic_check.py`): it rejected 4 of 25 original answers that the judge had called correct (care-02-q1, reassure-04-q1, tata-02-q2, care-12-q1). The project owner then read the four against the policy text (`eval/phase10/critic_owner_marks.csv`): 1 was a real flaw the judge had missed (reassure-04-q1 leaves out one of the two ambulance triggers) and 3 were nitpicks, so the critic wrongly rejected 3 of 25 correct answers (12%). That is above the 2 or fewer we set as the bar for turning it on by default, so it ships off. A rejection only costs a fallback to the verified original answer, and rejected 10 of 10 injected errors that the Verifier passes (5 dropped "not", 5 added unsupported sentences). The critic model is from the same family as the answerer, the sample is small and the injected errors are blunt, so read this as a smoke test. On the six recorded demos the rewrite was shown for 5 answers; one fell back because the critic found an added definition (`eval/phase10/demo_rewrites.jsonl`). The rewrite and critic are off by default in `scripts/app/assistant.py` (flag `paraphrase`), so no number in section 4 involves them; the live app turns the rewrite on with a checkbox. Tests use a scripted fake model, so they check the wiring, not the real model.

### Repair loop (optional, off for every evaluation)

When the Verifier refuses an answer, the app can re-run the Composer once with the Verifier's exact reasons (a quote that is not verbatim, a figure that is not in the cited chunk, a cited id that was not retrieved) (`scripts/app/repair.py`). The repaired answer is accepted only if the Verifier and the critic both pass it and every figure of the first answer is kept, so it cannot succeed by saying less. At most 2 attempts; anything still failing goes to the human review queue with both attempts logged, and a repaired answer is labelled as such in the trace.

Measured on the tune answers the Verifier had refused (`scripts/phase10/repair_check.py`, `eval/phase10/repair_summary.json`, 48 model calls): 15 refused answers, 11 recovered, and Haiku judged 10 of those 11 correct or rightly abstained (8 correct, 2 rightly abstained, 1 partly correct), with 0 unsupported additions flagged. Four were not recovered and stay in the review queue. Read this as a robustness result, not an accuracy gain: the 15 answers are 9 distinct questions seen under three prompts (the live prompt had 2 refusals in 56 tune questions, 1 of them recovered; the other 13 came from the two answer-prompt variants that were tried and not adopted), the judge is the same model family, and the final-set numbers were produced with the loop off.

Two rules run through the design: every rupee figure comes from a tool, never from the model, and a wrong answer is worse than an honest "not stated".

## 3. Evaluation design

**Questions.** 121 questions over the four policies. Each was written by an independent writer that saw only a section neighbourhood (an anchor chunk plus its linked chunks, at most 8), and checked by a second agent that answered it first; unclear questions were dropped. Some questions are "not stated" near-misses whose answer is absent from the policy (checked by search). 56 questions were used for every design decision. The other 65, the **final set** (59 answerable, 6 not stated), give the reported numbers. The final set was looked at twice, so it is a seen set. For comparisons that include the long-context baseline, a **30-question subset** of the final set is used (all 6 not-stated and 24 answerable, fixed seed), so every system is scored on identical questions.

**Retrieval metrics** are computed on the 59 answerable final questions. The gold chunks are the question's support chunks (named by the question writer, not verified by the project owner). Every system is cut to its top 5 chunks, the list length the answerer receives.

| metric | meaning |
|---|---|
| Hit@k | share of questions with at least one gold chunk in the top k |
| Recall@k | mean share of the question's gold chunks found in the top k |
| MRR@5 | mean of 1 / rank of the first gold chunk in the top 5 (0 if none) |
| nDCG@5 | rank-weighted gain with gold chunks as the relevant items |

**Answer metrics.** Each answer is judged against the expected answer and the neighbourhood text as *correct*, *partly correct* or *wrong*, or the system abstains ("not stated"). Abstaining is *right* when the policy is silent and *wrong* when it is not. **Accuracy** = (correct + rightly abstained) / questions. The judge is Claude Haiku, blind to the system; it is the same model family as the answerer (see Limitations).

## 4. Results

### 4.1 Retrieval: Hit@k, Recall@k, MRR on the 59 answerable final questions

| system | Hit@1 | Hit@3 | Hit@5 | Recall@1 | Recall@3 | Recall@5 | MRR@5 | nDCG@5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Random chunks of the right policy (floor) | 0.009 | 0.027 | 0.044 | 0.009 | 0.025 | 0.040 | 0.020 | 0.025 |
| Keyword search (BM25) | 0.220 | 0.492 | 0.576 | 0.195 | 0.458 | 0.559 | 0.354 | 0.398 |
| Embedding search (bge-small) | 0.288 | 0.424 | 0.593 | 0.263 | 0.398 | 0.542 | 0.387 | 0.410 |
| Hybrid: BM25 + embeddings, rank fusion | 0.271 | 0.559 | 0.661 | 0.237 | 0.508 | 0.636 | 0.412 | 0.453 |
| Hybrid + chunk titles + cross-references (frozen) | 0.305 | 0.525 | 0.661 | 0.271 | 0.475 | 0.636 | 0.430 | 0.467 |
| **Final system: HyDE query + frozen retrieval** | 0.831 | 0.932 | 0.983 | 0.780 | 0.898 | 0.958 | 0.884 | 0.885 |

Source: `eval/retrieval_final_metrics.csv`, made by `scripts/eval/retrieval_metrics.py` (no LLM). The last row is read from the stored runs of the final system.

**Correction (retrieval scoring fixed 20 Nov: piece ids now match parents).** Gold ids that name a piece of a chunk (a `~n` suffix) could never match the parent chunk ids the search returns, so every retrieval score was understated. Both sides are now scored on parent ids. The final system's Hit@5 rose from 0.729 to 0.983 and MRR@5 from 0.651 to 0.884; the messy-query test (20 tune questions, support-found@5) moves from 0.883 to 0.900 for HyDE alone and from 0.833 to 0.850 with analyzer rewrites, with the same 1 better, 3 worse, 16 same. Answer-level results in 4.2 onward are unaffected by this fix.

The final system finds a gold chunk in its top 5 for 98% of the questions and ranks one first for 83%, with MRR@5 0.884. The best search without HyDE is "Hybrid + chunk titles + cross-references (frozen)" (Hit@5 66%, MRR@5 0.430); the random floor is at 4%.

### 4.2 Answers: every system on the same 30 questions, same judge

| system (same 30 questions) | correct | partly | wrong | rightly abstained (of 6) | wrongly abstained | accuracy |
|---|---:|---:|---:|---:|---:|---:|
| LLM alone, no documents | 0 | 0 | 0 | 6 | 24 | 20% |
| Whole policy wording pasted in the prompt | 22 | 1 | 5 | 2 | 0 | 80% |
| Naive RAG | 11 | 3 | 2 | 5 | 9 | 53% |
| Improved RAG (hybrid search, policy filter) | 14 | 3 | 0 | 6 | 7 | 67% |
| **Final system (adds HyDE query rewriting)** | 20 | 3 | 1 | 6 | 0 | 87% |

Source: `eval/phase9/baseline_b_table.csv`. Pasting the whole wording costs about 46,000 input tokens per question, which is why only 30 questions were run.

Pasting the whole wording answers the most questions (22 correct) but gets 5 wrong and abstains rightly on only 2 of the 6 unanswerable ones. The final system gets 1 wrong and abstains rightly on 6 of 6.

**Repeat runs: is 87% against 80% more than noise?**

| system | correct + rightly abstained, runs 1 to 3 | wrong per run | mean accuracy | range |
|---|---:|---:|---:|---:|
| Final system | 26/30, 27/30, 27/30 | 1, 1, 2 | 88.9% | 86.7% to 90.0% |
| Whole policy wording pasted in | 24/30, 23/30, 25/30 | 5, 5, 3 | 80.0% | 76.7% to 83.3% |

Paired tests on the same 30 questions. McNemar (exact), per run: run 1: final only right 4, whole wording only right 2, p = 0.69; run 2: final only right 6, whole wording only right 2, p = 0.29; run 3: final only right 4, whole wording only right 2, p = 0.69. Paired bootstrap over questions (each question's success rate averaged over the runs, 10,000 resamples): final minus whole wording = +8.9 points, 95% interval -4.4 to +23.3; 6 questions better for the final system, 3 better for the whole wording, 21 equal.

**Not distinguishable from noise at 30 questions.** The final system is ahead in every run and its range does not overlap the baseline's, but the paired interval includes zero and no single-run McNemar test is significant, so the data are consistent with no real difference; the sign is consistent, the size is uncertain. Run-to-run spread (highest minus lowest run) is 1 answer(s) of 30 for the final system and 2 for the whole wording, against a gap of 2 answers in run 1.

Source: `eval/repeat/results.csv` and `summary.json`, made by `scripts/eval/repeat_runs.py`. Run 1 is the stored run behind the table above (so the headline numbers are unchanged); runs 2 and 3 are fresh samples with the run number in the cache key and the same Haiku `judge_v2`, in batches of 10 answers instead of 8 (to stay inside the call budget). The final system's HyDE query was made once per question and reused in run 3, so the repeats vary the answer-writing step and the baseline, not retrieval. Accuracy here means correct plus rightly abstained, judged on the raw answer (the Verifier refused 3 of the 30 in run 2 and 2 in run 3).

### 4.3 Answers on all 65 final questions, same judge

| system (same 65 questions) | correct | partly | wrong | rightly abstained (of 6) | wrongly abstained | accuracy |
|---|---:|---:|---:|---:|---:|---:|
| LLM alone, no documents (abstains on everything) | 0 | 0 | 0 | 6 | 59 | 9% |
| Improved RAG (hybrid search, policy filter) | 31 | 8 | 0 | 6 | 20 | 57% |
| **Final system (adds HyDE query rewriting)** | 48 | 7 | 4 | 6 | 0 | 83% |

Source: `eval/phase8/final_tables.csv`. The LLM-alone system abstains on every question, so its row does not depend on the judge.

**Hand-checked sample.** The project owner re-read 28 answers (14 final questions, each for two systems: the final system and the whole wording pasted in) and compared them with the judge (`eval/phase9/hand_checked.csv`). Owner and judge agree on 26 of 28 answers. On these 14 questions, which were chosen because they were disputed, the owner counts correct or rightly abstained:

| System | Owner | Judge |
|---|---:|---:|
| Final system (HyDE + retrieval) | 11 of 14 | 10 of 14 |
| Whole policy wording pasted in | 7 of 14 | 8 of 14 |

Small n, and a sample picked for disagreement, so it is a check on the judge, not a measure of the systems.

### 4.4 Cost questions

20 cost cases, scored as exact when the rupee figure is within Rs 1 of the gold figure. The gold figures come from the same cost engine the agent calls, so the last two rows check consistency with the engine, not independent truth.

| system | cases | exact | rate | 95% interval |
|---|---:|---:|---:|---:|
| LLM alone | 20 | 8 | 40% | 22-61% |
| Retrieved passages and parameters, no cost engine | 20 | 18 | 90% | 70-97% |
| Agent with the cost engine | 20 | 20 | 100% | 84-100% |
| Agent with the cost engine, leaving out the 4 cases its tool had no field for | 16 | 16 | 100% | 81-100% |

Source: `eval/phase9/cost_benchmark.csv`; intervals are Wilson 95%. The last row leaves out the 4 cases (c11 to c13, c18) that needed an input the agent's out-of-pocket tool had no field for when the 25 Nov run was made (months of pre-existing cover, or sum insured already used); it is kept so the rows can be compared with the earlier runs. Tata's premium cases use its deductible variants, but no out-of-pocket case applies a deductible.

**Re-run with HyDE search (25 Nov), then a tool fix (25 Nov): read the agent row as a development-set number.** The agent's clause search has used HyDE since 24 Nov; the first benchmark run (19 Nov) used plain search and gave 20 of 20. In the 25 Nov re-run the agent was exact on 18 of 20, level with the passages-without-engine system. Both new misses (c12, c13) were among the 4 cases its tool had no field for: it gave the engine's figure without the sum insured already used, and said in its answer that the figure ignores it. **After seeing that result we added the missing inputs to the agent's out-of-pocket tool (`sum_insured_used`, `pre_existing_months`) and re-ran only those 4 cases (c11, c12, c13, c18) for the agent.** The agent was then exact on all 4, so the table shows 20 of 20. This is a fix made after seeing the re-run, on the same 20 cases, so 20 of 20 is a development-set number, not a fresh test. It also mixes two runs: the other 16 cases are from the 25 Nov run, made before the tool change and not repeated. The agent rows come from searches that all used HyDE (30 clause searches across the stored agent runs, none fell back to plain search). Each row is one run of a sampled agent, so the change cannot be split between the tool fix and ordinary run-to-run variation (the repeat runs in 4.2 cover clause answers only, not this benchmark).

### 4.5 Verifier on planted errors

Forty quotes taken from correct answers each had one error planted (ten each: a dropped "not", a changed number, an opposite word, a sentence from another policy), plus 10 unmodified controls.

| case | sentences | flagged by the current Verifier |
|---|---:|---:|
| dropped "not" | 10 | 10 |
| changed number | 10 | 10 |
| opposite word | 10 | 10 |
| sentence from another policy | 10 | 10 |
| unmodified controls (should not be flagged) | 10 | 0 |
| **all planted errors** | 40 | 40 |

Source: `eval/phase8/adversarial_results.csv`. An earlier rule, built to cut false refusals, let a dropped "not" through (0 of 10); the current rule was designed after seeing the final-set refusals, so this is not independent evidence. Every planted error sits inside a quote, the one place the quote check looks.

The 24 Nov checks (an answer built from passages must cite one; each figure must be in the chunk its sentence cites; months and years are now checked) keep all 40 caught and all 10 controls passing, and refuse no more of the final system's 65 answers than before (3, `eval/phase8/verifier_rerun.csv`). They catch an uncited claim. They do not catch a right figure attached to the wrong benefit in the same chunk, or an unquoted paraphrase that reverses a clause; a check that a figure sits next to the same subject in the cited chunk was tried and dropped, because it raised refusals on the final system's 65 answers from 3 to 18.

### 4.6 Fit reports

Automatic checks over the persona reports in `reports/`:

| check | passed |
|---|---:|
| cited chunk ids exist | 334 of 334 |
| quotes are verbatim | 591 of 591 |
| quotes found in the policy file | 591 of 591 |
| figures match the cost engine | 409 of 409 |
| disclaimer present | 20 of 20 |

Source: `eval/phase456/report_checks.json`.

### 4.7 Answering only when confident

Could the final system hold back its least confident answers? This is measured on the final system's own answers to the 65 final questions (the 59 it answered, Haiku verdicts; accuracy here counts *correct* only, so partly correct counts as an error). The confidence signal is the top fused retrieval score of its HyDE search.

![risk-coverage](eval/phase8/risk_coverage.png)

| coverage (share answered) | accuracy among answered | answered |
|---|---:|---:|
| 100.0% | 81.4% | 59 |
| 94.9% | 80.4% | 56 |
| 83.1% | 83.7% | 49 |
| 66.1% | 82.1% | 39 |

The answer is no, not with this signal: accuracy stays between 80% and 84% whatever share is held back. The fused score saturates (for 39 of the 59 answers both searches rank the same passage first), and the Verifier-plus-citations signal in the plot does no better. A useful abstention rule needs a different signal, such as a check that the cited passage supports the sentence.

Source: `eval/phase8/risk_coverage.csv`, made by `scripts/phase8/e2_risk_coverage.py` (no LLM; HyDE queries stored in `eval/phase8/r1_hyde_queries.jsonl`).

## 5. Design decisions

- **Code does the arithmetic.** Every rupee figure comes from the cost engine; the model picks tools and explains.
- **A step stays only if it gains at least 3 correct answers.** HyDE retrieval passed and is the default. A plain-language composer gained one and is an optional mode; a paraphrase pass and fused query rewrites did not help and are off (`eval/phase7/REPORT.md`).
- **The analyzer is credited for routing and missing-field questions only.** The retrieval gain comes from HyDE.
- **Abstaining counts as part of correctness.**
- **All decisions on the 56 tuning questions.** The final set is labelled as seen twice.

## 6. Limitations

- **Same-family judge.** The judge (Haiku) is from the same model family as the answerer. A second-family judge did not pass calibration, so there is no independent check of the verdicts.
- **Final set seen twice.** Retrieval was chosen on the tuning questions only, but every final-set number comes from a set that has been looked at. One run per row, small n.
- **Support chunks are writer-declared.** Retrieval gold was not verified by the project owner, and section-level hits are easier than chunk-level recall.
- **Cost gold comes from the engine.** The cost benchmark checks agreement with the engine, not independent truth. Out-of-pocket cases with a deductible, and cases that need a Policy Schedule value, are not included.
- **Long-context baseline on 30 questions.** Pasting the wording is too expensive to run on all 65.
- **Documents.** Four policies only: Aditya Birla Activ One was dropped because its wording and rate chart carry different UINs, so no complete document set could be tied together (`log.md`). ReAssure's rate chart is non-monotone at age 60 as printed (the "60" row is below "56-59"); the engine uses the printed cells. The agent has no rule for dependent children.
- **Verifier.** It checks provenance (citations, verbatim quotes, figures in the cited chunk), not meaning: a right figure attached to the wrong benefit in the same chunk, or an unquoted paraphrase that reverses a clause, still passes (both are kept as known-miss tests in `tests/verify/test_verifier.py`; the optional critic, see "Rewrite and critic", is the second line for them, and was checked only on injected errors, not on these two answers). The quote rule was designed after seeing final-set refusals, and the catch rate is measured on 40 hand-built injections, all of them inside quotes, so it is not a guarantee. "Which policy is best" is not evaluated.
- **Known answer failures, one fix tried and not adopted.** The wrong or partly correct answers share three patterns: a second exception or condition is left out; an opening Yes/No contradicts the body; "not stated" is returned although a neighbouring piece of the same list names the item. A stricter answer prompt (v4) and an option that adds sibling pieces of retrieved chunks were tried on the 56 tuning questions. Neither passed the adoption rule: correct plus rightly abstained stayed at 47 of 56 for all three runs (needed +3), and Verifier refusals rose from 2 to 8 (v4) and 5 (v4 with siblings). Both changes were dropped; the final-set numbers use the original prompt. Rows are in `eval/phase10/`.
- **Follow-ups.** Multi-turn handling is covered by 16 scripted test conversations with a fake model (`tests/app/test_conversation.py`) and by 4 live conversations with the real model: 6 of 6 checks passed, 19 calls (`eval/phase9/followup_live.txt`). Four conversations is a smoke test, not a measured success rate.

## 7. Repository layout

    README.md               this file: design, metrics, results
    docs/DEMO_SCRIPT.md     3-minute demo script
    docs/results_page.html  all results on one page, with charts
    docs/architecture_final.png  architecture diagram
    docs/data_notes/        how the documents were parsed and chunked, per-insurer settings
    docs/archive/           the previous architecture diagram (Mermaid source), kept for reference
    log.md                  decision log, including the frozen retrieval configuration
    manifest.csv            the twelve documents of the four policies (policy, type, source URL)
    requirements.txt        pinned extraction stack and retrieval stack
    reports/                fit reports for four synthetic personas (P1 to P4), per policy and compared
    data/                   raw/ (the twelve source PDFs as downloaded), parsed/ (text, chunks and rate tables built from them;
                            chunks_pre_v1/ and stripped_v0_unpinned/ are kept for docs/data_notes), index/ (search indexes),
                            params/ (verified parameters), rules/, eval/
    scripts/retrieval/      BM25, embeddings, hybrid search, query rewriting
    scripts/answer/ app/    answer prompts, analyzer, composer, assistant, Streamlit apps, plain-language rewrite and critic
    scripts/agent/ cost/    thin agent and the cost engine
    scripts/verify/         Verifier
    scripts/report/         persona fit reports
    scripts/params/ index/  parameter extraction; passages and cross-reference graph
    scripts/phase1/         parsing, OCR, header stripping, chunking, rate-chart extraction
    scripts/eval/           question set construction, retrieval scoring, judge
    scripts/phase7/ 8/ 9/   answer comparison, final tables and Verifier test, long-context baseline, cost benchmark
    scripts/phase10/        critic check on tune answers, rewrites of the recorded demos
    scripts/round2/ round3/ frozen final question set and the earlier systems
    scripts/results/        builds this README's tables from the result files
    tests/                  tests per component
    eval/                   questions, neighbourhoods, judge verdicts and result tables
                            (phase456 parameters and reports, phase7 answers and traces, phase8 final tables, phase9 baselines and cost, phase10 critic check and demo rewrites)

The folder names `phase1` to `phase9` and `round2`/`round3` are the order the work was done in; the code refers to them by path.

## 8. Setup and reproduction

    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt

Run scripts with the project interpreter. The text-extraction stack is pinned because the extracted text, and so every chunk and test result, depends on the exact versions (pypdf 6.9.1 and 6.21.2 give different text). OCR needs the `tesseract` program (`brew install tesseract`, with the `eng` data); only Tata's scanned wording needs it.

1. Documents: `python scripts/download_and_check.py` downloads what it can and prints what to fetch by hand into `data/raw/<policy_id>/`; check that wording, customer information sheet and rate chart show the same UIN.
2. Parse and chunk (no key): `scripts/phase1/` (`strip_headers.py`, `chunk_build.py`, `extractor_rule.py`, `crosscheck.py`), see `docs/data_notes/`.
3. Search indexes: `scripts/retrieval/build_index.py` (embedding model BAAI/bge-small-en-v1.5).
4. Retrieval metrics (no LLM): `PYTHONPATH=scripts .venv/bin/python scripts/eval/retrieval_metrics.py`.
5. Rebuild this README's tables from the result files: `.venv/bin/python scripts/results/make_readme.py`.

Never put API keys in files or chat; keep them in environment variables.
