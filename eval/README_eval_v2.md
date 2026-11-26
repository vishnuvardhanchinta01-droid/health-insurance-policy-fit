# Evaluation v2: design, controls, limits, how to rerun

No API keys and no paid API calls were used. Every LLM step was done by fresh-context Claude Code agents that saw only the files named in their task.

## Why v2
The chunk-level evidence design (v1) was slow for the owner to confirm and many questions were bad (of 17 evidence rows: 7 ok, 6 bad question, 4 "needed chunk missing").
v2 changes the unit and the roles:
- gold unit = a **section neighbourhood** (an anchor chunk plus linked, parent and sibling chunks, at most 8, full text), not one chunk;
- questions are written by an independent writer who sees only the neighbourhood, and checked by a second agent who answers the question first;
- the system's answers are produced by an answerer that sees only the retrieved passages, and judged by a separate judge;
- the owner samples (`eval/sanity_v2_15.csv`) instead of confirming every chunk.
`eval/gold_checked_v1.csv` (16 rows, owner-ticked chunk ids) stays as the small chunk-level check set.

## Pipeline and files
| step | what | script | output |
|---|---|---|---|
| 1 | owner-checked chunk set | `scripts/eval/build_gold_checked_v1.py` | `eval/gold_checked_v1.csv` |
| 2 | 48 neighbourhoods (12 per policy), tune/held-out split by connected components, no chunk in both | `build_neighbourhoods_v2.py` | `eval/neighbourhoods_v2.jsonl` |
| 3 | writers, checkers, regeneration, absence check | `v2_writer_io.py`, `v2_checker_io.py`, `v2_regen_io.py`, `v2_notstated_io.py`, `build_questions_v2.py`, `build_sanity_v2.py` | `eval/questions_v2.csv`, `questions_v2_rejected.csv`, `sanity_v2_15.csv`; agent files in `data/agent_io/v2_*` |
| 4 | retrieval scoring (no LLM), 24 configs, floors | `score_v2.py` | `eval/retrieval_v2_results.csv/.md`, `gold_checked_v1_results_*.csv` |
| 5 | answer step and judge | `scripts/answer/answer.py`, `scripts/eval/judge.py` | `eval/answers_v2_agents.csv`, `eval/judgements_v2_agents.csv`; batches in `data/agent_io/<run>/` |

## Controls
- **Split hygiene:** anchors whose neighbourhoods share any chunk are one component and go to the same side; the script asserts that no chunk id is in both splits.
- **Writer rules, checked by script:** policy named, no references ("the above", clause numbers), no copying of more than 4 consecutive words from any chunk, keyword question 3 to 8 words, support ids inside the neighbourhood, `needs_multi` consistent with the number of support ids.
- **Checker:** answers first from the neighbourhood alone, then compares with the expected answer. Reject if answerable is not yes, natural or self-contained is 3 or lower, or the answers do not match. One rewrite with the reason, then drop. Rejected rows are kept in `eval/questions_v2_rejected.csv`.
- **Not-stated questions:** near misses (a specific number, provider or charge next to a fact the text states). Absence is checked by BM25 top-10 over the whole policy plus an exact-term search over wording and CIS, read by a fresh agent. Present anywhere means dropped (3 were dropped and replaced once).
- **Retrieval floors:** random top-k from the same policy (200 draws per question) and plain BM25. The config was chosen on the tune split by a rule written before looking at held-out, frozen in `log.md` with the sha256 of `questions_v2.csv` and `passages.jsonl`, and the held-out split was run once (`eval/retrieval_v2_runs.json`; the script refuses a second run or a changed question file).
- **Answerer blindness:** a batch file holds only an opaque id, the question and the top-5 passages (policy-filtered). No question type, no neighbourhood, no expected answer. The answer prompt (`scripts/answer/ANSWER_PROMPT.md`) was allowed to change on the tune run only; its sha256 is stored in every answer row. Systems: D (frozen config), C (naive RAG: plain BM25 top-5, no expansion, no prefix), A (no passages at all).
- **Judge blindness:** the judge sees the question, the neighbourhood text, the expected answer and the answer with citation markers removed; no ranks, no run name. Citation validity (cited labels exist, cited chunks inside the neighbourhood) is computed by script, not by the judge.
- **Judge calibration:** 20 answerable questions get two control answers, the expected answer verbatim (should be "correct") and the expected answer of another neighbourhood of the same policy (should be "wrong"), mixed blindly into the judge batches. The agreement rate is reported with the held-out D run; three of them are in the owner sheet.

## Known limits
- Writer, checker, answerer and judge are the **same model family**. Systematic blind spots are shared; the owner sample is the only independent check.
- **Section-level hits are easier than chunk-level recall.** A hit anywhere in a 3-chunk neighbourhood counts. Read section-hit together with support-found and with the `gold_checked_v1` rows.
- **Support ids are writer-declared, not owner-verified** (the checker disagreed on 3 of 96). Any support-found number carries this label.
- The checker scored most keyword queries 3 or 4 on naturalness, so the rule "natural 3 or lower is rejected" removed many keyword rewrites; the kept keyword set is skewed to the more descriptive queries.
- Small samples: 51 tune and 35 held-out answerable questions, 12 not-stated; differences of a few points (for example expansion on or off) are within noise.
- Tata's wording is OCR text; Tata is reported separately everywhere. Some Tata and Aspire chunks are garbled and the writer or checker may have skipped them.
- Agent runs are **not bit-reproducible**. Everything they produced is stored (`data/agent_io/**`, `eval/answers_v2_agents.csv`, `eval/judgements_v2_agents.csv`); rerunning gives different wording and may change verdicts.
- Checkers ran four neighbourhoods per agent (not one) to save cost; each neighbourhood still went through the two stages.

## How to rerun
```
.venv/bin/python scripts/eval/build_neighbourhoods_v2.py
.venv/bin/python scripts/eval/v2_writer_io.py make        # then one writer agent per NB-*.md (see RULES.md); v2_writer_io.py check
.venv/bin/python scripts/eval/v2_checker_io.py            # then checker agents; v2_regen_io.py tasks|merge|recheck for the rewrite pass
.venv/bin/python scripts/eval/v2_notstated_io.py          # absence-check inputs for the not-stated questions
.venv/bin/python scripts/eval/build_questions_v2.py; .venv/bin/python scripts/eval/build_sanity_v2.py
.venv/bin/python scripts/eval/score_v2.py --split tune     # pick one config, write PHASE2 FROZEN CONFIG to log.md, then --split held_out --configs "<name>"
.venv/bin/python scripts/answer/answer.py prepare --run tune_D --split tune --system D   # agents write answers_NN.json; then collect
.venv/bin/python scripts/eval/judge.py prepare --run tune_D [--calibrate]                # agents write jout_NN.json; then collect, report
```
Set `HF_HUB_OFFLINE=1` once the BGE model is cached. `--backend anthropic|gemini` exists in both answer and judge scripts as a stub only (it would read a key from the environment, never print it, and is not run).

## Round 2 (tune-only improvements, frozen config v2, fresh final test)
Files are in `eval/round2/` and `scripts/round2/`; the numbers and decisions are in `eval/round2/REPORT.md`. Summary:
- Judge v2 (`scripts/round2/judge_v2.md`) sees the retrieved passages; calibration 29/30 on tune, invented sentences 4/4. Re-judged: tune_D and the old held-out runs (labelled "development test, seen once").
- Answer prompt v2 (`answer_prompt_v2.md`) accepted on tune; reranker rejected on tune by the rule fixed beforehand. Frozen in `FROZEN_v2.json` (`check_frozen_v2.py` verifies the hashes).
- Final test: `eval/questions_v2_final.csv` (split "final", 65 questions, 24 new neighbourhoods in `neighbourhoods_v2_final.jsonl`), runs A, C, D-old, D-new in `eval/round2/answers_r2.csv`, judged in `judgements_r2.csv`, retrieval metrics in `final_retrieval_results.csv`. The final test was run once; nothing was changed after seeing it.
- Rerun order: `final_io.py assign|make|check`, writer agents, `final_build.py draft|checker-prep|checker-merge|ns-prep`, `final_questions.py`, `answer_r2.py prepare|collect`, `judge_v2.py prepare|collect|report`.

## Phase 4 to 6 (parameters, cost engine, fit reports)
Full results: `eval/phase456/REPORT.md`. Frozen retrieval and answer configs were only called, never changed.
- Parameters: `data/params/<policy>.json` (24 fields, verbatim-quote gate 100%), blind agreement 29/35 (`scripts/params/blind_agreement.py`), one late correction in `data/params/corrections_phase456.json`.
- Cost engine: `scripts/cost/` (premium, out_of_pocket, dated rules config). Tests: `.venv/bin/python tests/cost/test_premium.py`, `test_oop.py`, `test_citations.py`. Rate round trip: `scripts/cost/rate_roundtrip.py`. Cell check: `scripts/cost/cell_check_prep.py [--compare]`.
- Fit reports: `.venv/bin/python scripts/report/build_reports.py` then `check_reports.py` (writes `reports/`, `eval/phase456/report_sanity.csv`). Two checker agents flagged 20 of 137 statements; 14 fixes, 1 open, 5 false alarms.
- Rerun order: blind_agreement, rate_roundtrip, the three tests, build_reports, check_reports.

## Phase 7 (client, assistant, round 3, judge, agent)
Full results: `eval/phase7/REPORT.md`. LLM client `scripts/llm/client.py` (providers gemini, anthropic, ollama, claude_cli, fake; cache in `data/llm_cache`; usage in `eval/phase7/usage.csv`).
- Budget: `LLM_MAX_CALLS` (default 120) caps uncached claude_cli calls, count kept in `usage.csv` (`cli_count`); at the cap the judge script saves, prints done/remaining and exits 3. Raise it and rerun the same command to resume. A claude_cli limit error is not retried.
- Judge (same family as the answerer, judged blind): `JUDGE_PROVIDER=claude_cli JUDGE_MODEL=haiku JUDGE_TAG=haiku .venv/bin/python scripts/phase7/judge_llm.py calib|judge|agree` (PYTHONPATH=scripts). Calibration 30/30, invented 4/4; agreement with the Claude-agent judge on D-new 96.9%, kappa 0.953. Output `eval/phase7/judgements_haiku.csv`.
- Ladder: `scripts/phase7/ladder.py answers` then judge each `ladder_R*` label (see REPORT.md table).
