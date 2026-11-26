# Phase 7 report: client, assistant, round 3, judge, agent

Decision support on public documents; not insurance advice.

## Providers and budget
- LLM_PROVIDER=claude_cli (no API key; same subscription allowance as interactive sessions). Answers: sonnet; bulk (rewrites, HyDE, judge): haiku. GEMINI_API_KEY set, ANTHROPIC_API_KEY unset, Ollama down.
- Uncached calls in eval/phase7/usage.csv: claude_cli haiku 590, sonnet 378, gemini 5 (3 flash-lite, 2 flash-preview; all Gemini judging attempts failed or missed the bar).
- Hard call budget: env LLM_MAX_CALLS (default 120) counts only uncached claude_cli calls; the running count is the `cli_count` column of usage.csv and spans processes. At the budget the client raises BudgetReached; the judge script saves finished batches, prints items done and remaining, and exits with code 3. A claude_cli usage-limit error is never retried (LimitReached). Rerun the same command after raising the budget: finished batches and cached calls are not repeated. Tests: tests/llm (budget counted across "processes", cached items still served after the budget, limit error not retried).
- Judge run so far used 59 of the 120 budgeted calls (count started at 0 when the budget was added).

## Step 4: judge
**Label: same family as the answerer, judged blind.** The judge is Claude Haiku (claude_cli); answers come from Claude Sonnet/Haiku. This does NOT remove the same-model-family limitation in docs/known_limitations_generalisation.md. "Blind" means the items carry no system or rung name, are shuffled (seed 11) and sent 8 per call; the judge never knows which system wrote an answer.
- Why not Gemini: gemini-3.8/3.7/3.6/3.5 and 3-flash-preview were overloaded (503 or timeouts) after 20 backoff tries; gemini-3.1-flash-lite calibrated 21/30 with 3/4 invented flagged (below the bar). A Gemini retry script stays as an optional overnight extra (JUDGE_PROVIDER=gemini JUDGE_MODEL=...). Cross-family agreement is reported only if that judge passes calibration; none does so far.
- Calibration (30 items, bar 27/30 and 4/4 invented flagged): **Haiku 30/30, invented sentences 4/4**. Sonnet fallback was not needed and not run. Caveat: 8 false unsupported flags on correct calibration items (K11 to K18), so Haiku over-flags "unsupported_addition"; read the unsupported counts as an upper bound.
- Agreement with the earlier Claude-agent judge on D-new (final, 65): **96.9% (63/65), Cohen's kappa 0.953**. correct 31/32, partly_correct 7/9, rightly_abstained 6/6, wrongly_abstained 19/20, wrong 0/0 (class absent). Unsupported flags: agent judge 2, Haiku 3. Disagreements: eval/phase7/judge_disagreements.csv. This is agreement between two Claude judges, not independent validation.
- Not done: the old held-out set (42) re-judge (optional, allowance kept).

## Ladder on the 65 final questions (Haiku judge, eval/phase7/judgements_haiku.csv)
**Label: final set, seen twice.** The 65 final questions were used once for Round 2 and a second time here; the retrieval method (M3) was chosen on the tune split only, but every number below is on a set that has been looked at before. One run per rung. No rejudging: all columns come from the existing judged file.

| rung | correct | partly | wrong | rightly abstained (of 6 not-stated) | wrongly abstained | unsupported_addition |
|---|---|---|---|---|---|---|
| R0c (round-2 pipeline, rerun in ladder) | 31 | 6 | 6 | 5 | 17 | 3 |
| R1 (+HyDE retrieval, M3) | 48 | 7 | 4 | 6 | 0 | 1 |
| R2 (+analyzer follow-ups, composer prompt v3) | 49 | 8 | 2 | 6 | 0 | 0 |
| R3 (+paraphrase pass) | 48 | 6 | 5 | 6 | 0 | 2 |
| R1a (side rung: analyzer rewrites fused) | 40 | 6 | 4 | 6 | 9 | 3 |

Reading: HyDE removes the wrongly-abstained answers (17 to 0), the main gain. R2 is ahead of R1 by a small margin; with 65 questions and one run each a one- or two-question difference is within noise. R3 adds nothing. R1a is worse than R1. The R0c row differs from Round 2 final_Dnew (32/8/0/6/19 by the agent judge) because it is a rerun judged by Haiku; compare rungs with each other, not across judges. Haiku over-flags unsupported additions, so read that column as an upper bound.

### Adoption rule, applied as written
Rule: a rung stays in the default path only if correct + rightly_abstained rises by at least 3 over the rung before it without raising unsupported_addition; otherwise it is reported as "tried".
- R1 (HyDE): 36 to 54 (+18), unsupported 3 to 1. **Passes. Default path.**
- R2 (composer, prompt v3): 54 to 55 (+1), unsupported 1 to 0. **Does not pass the rule** (bar is +3). **Not the default.** (An earlier version of this line kept R2 as the default for readability; withdrawn in Phase 8: with the tightened Verifier R2 has 5 refusals against R1's 3 of 65.) The composer stays as an optional plain-language mode (flag composer v3: plain answer, quote, documents and deadlines, what to check next). It costs no extra LLM call.
- R3 (paraphrase): 55 to 54, unsupported 0 to 2. **Fails. Off by default, reported as "tried".**
- R1a (rewrites fused): worse than R1 (wrongly abstained 9, correct 40). **Off by default, reported as "tried".**

### Tune-split R1 against R2
Not available. The ladder was run on the final set only; no R2 tune run exists in any file, and none was run for this edit. What exists on tune is retrieval only (R1's method M3 HyDE): support-found@5 0.615 to 0.923 on tune_indirect and 0.853 to 0.905 on the old tune set (r3_tune.log).

## Other Phase 7 results (from log.md)
- Client and Verifier tests: tests/llm 9 of 10 pass (the live Gemini smoke test fails while Gemini is overloaded); tests/verify 13/13; tests/app 2/2; cost tests unchanged (32, 35, 10, 7, 33, 10 passing).
- Agent (Step 5): 18/20 strict (20/20 with the lenient policy-name match added after seeing two name-variant misses, a post-hoc change) vs pipeline 17/20; the pipeline fails the three not-stated tasks. Traces in eval/phase7/traces. 20 tasks is small.
- Round 3 retrieval (tune): baseline .615 indirect / .853 old; M3 HyDE .923 / .905 adopted; M2 failed the old-tune guard; M4 +0.077 below the +0.08 bar.
- App: Streamlit 1.67 launches; review queue eval/phase7/review_queue.jsonl.

## Limits
Same-family judge (above). One run per rung. Haiku over-flags unsupported additions. Gemini judge not validated. Ladder judging mixed no systems within a batch (each batch holds one rung), so batch-level context effects were not controlled.
