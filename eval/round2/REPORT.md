# Round 2 report (tune-only improvement, freeze, one fresh final test)

All LLM work was done by fresh-context Claude Code sub-agents (no API, no key). Everything below was decided on the TUNE split; the final test was run once after the freeze lines were in log.md.

## Step 0 to 3 (tune, n = 56 answers: 51 answerable + 5 not-stated)
- Hash check OK (passages.jsonl, questions_v2.csv, rules manifests); tests/retrieval/test_phase2.py passes.
- Error analysis of the 16 non-good tune_D answers: a retrieval miss 5, b incomplete 6, c abstained though answer was retrieved 0, d invented 0, e judge/gold flaw 5 (`error_analysis_tune.csv`). Proposed fixes: a -> better retrieval (tried reranker), b -> prompt "use all passages, state conditions", e -> judge that sees the retrieved passages.
- Judge v2 (`scripts/round2/judge_v2.md`): 29/30 on the tune calibration set, invented sentences flagged 4/4, 3 extra "unsupported" flags (on wrong/partly items). No prompt fix needed.
- Judge v2 on the old tune answers: correct 37, partly 8, wrong 1, rightly_abstained 5, wrongly_abstained 5, unsupported 1 (old judge: 35/7/4/5/5): the 3 fewer "wrong" were true facts from retrieved passages.
- Prompt v2 on tune (same retrieval): correct 39, partly 7, wrong 0, rightly_abstained 5, wrongly_abstained 5, unsupported 1. correct+rightly_abstained 42 -> 44, unsupported 1 -> 1: accepted first try.
- Reranker (ms-marco-MiniLM-L-6-v2, CPU, top 20 -> 10): tune support-found@5 0.853 -> 0.859 (rule: +0.03), ReAssure falls: rejected. 1.19 s per question vs 0.02.

## Frozen config v2
hybrid|prefix|expand|parent + answer_prompt_v2 + judge_v2, no reranker (`FROZEN_v2.json`, log.md line "PHASE2 FROZEN CONFIG v2"). Because the reranker was rejected, D-new and D-old share the retrieval; they differ only in the answer prompt.

## Final test (`eval/questions_v2_final.csv`, 65 questions, written after the freeze)
24 neighbourhoods (6 per policy, chunk-disjoint from v2 and each other). 59 answerable (12 direct, 24 indirect, 14 multi_hop, 3 numeric, 3 exception, 3 false_premise) + 6 not-stated (verified absent by BM25 top-10, exact-term search and a fresh agent). 1 question dropped by the checker, 3 first-draft not-stated replaced. Slots with no candidate (Tata benefit, Care claim, Aspire claim) were replaced by extra waiting-period anchors.

| run | correct | partly | wrong | rightly_abst | wrongly_abst | unsupported |
|---|---|---|---|---|---|---|
| A (no passages, prompt v2) | 0 | 0 | 0 | 6 | 59 | 0 |
| C (plain BM25 top-5, prompt v2) | 30 | 4 | 1 | 6 | 24 | 4 |
| D-old (frozen retrieval, v1 prompt) | 32 | 6 | 0 | 6 | 21 | 1 |
| D-new (frozen config v2) | 32 | 8 | 0 | 6 | 19 | 2 |

Retrieval on the final answerable questions (n = 59): section-hit@5 / support-found@5 / anchor-hit@5 / coverage@10: plain BM25 0.593 / 0.525 / 0.271 / 0.332; hybrid frozen 0.678 / 0.602 / 0.373 / 0.445; random floor 0.093 / 0.031 / 0.032 / 0.062. Indirect questions (paraphrase, no policy term): hybrid section-hit@5 0.50, support-found@5 0.458, versus 0.75 for direct questions.

## What the numbers say
- Retrieval, not the answerer, is the bottleneck: 19 to 21 of 59 answerable questions are abstained because the answer was not in the top 5, concentrated in indirect scenario questions (11 to 13 of 24 wrongly abstained).
- Hybrid + prefix + expansion beats plain BM25 on retrieval (support-found@5 0.60 vs 0.53) but the answer-level difference (32 vs 30 correct) is within noise at n = 59.
- Prompt v2 vs v1: same correct count, 2 fewer wrongly abstained, 2 more partly, unsupported 1 -> 2 (exception questions). Not a clear improvement on the fresh test; its tune gain (+2) did not grow.
- Numeric: D-new 3/3 correct, D-old 1 of 3, C 2 of 3 + 1 wrong (arithmetic shown by prompt v2).
- Tata (OCR) is the weakest policy for D-new (8 correct, 7 wrongly abstained of 17).
- Leak check: 0 of 6 not-stated questions answered with an invented fact in any run.

## Development test (old held-out, 42 questions, seen once) re-judged with judge v2
D correct 24, partly 9, wrong 0, rightly_abstained 7, wrongly_abstained 2, unsupported 0. C 19/9/0/7/7 (unsupported 1). A 0/6/0/7/29 (unsupported 8). Labelled development test: nothing was chosen from it.

## Limits
Same model family for writer, checker, answerer and judge; support ids writer-declared; final set small (59 + 6); the final set is harder by design (indirect 24 of 59), so the absolute numbers are lower than on v2; D-new vs D-old differ by 1 to 2 questions per cell. The stretch cross-policy questions were not done. The owner sample `final_sanity_15.csv` is still to be filled; flagged questions would be dropped afterwards.
