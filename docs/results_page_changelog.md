# Results page changelog

Changes to `docs/results_page.html`, newest first.

## 25 Nov 2026

- Cost table: agent row re-run with HyDE clause search: 18 of 20 exact (was 20 of 20 with plain search); note added on what changed.

## 24 Nov 2026

- Risk-coverage section rebuilt from the final system's answers (it had used the improved-RAG answers), and its conclusion changed: the retrieval-score signal does not separate right from wrong answers.
- Internal run labels replaced by the README's system names; this changelog moved out of the page.
- Verifier: refusal counts re-run with the 24 Nov rule (fused-rewrites row now 9 / 6, was 9 / 5); a note on what the new checks do and do not catch.
- Cost table: the 16-case row reworded. Documents limitation now says which insurer was dropped and why.

## 23 Nov 2026

- Added the retrieval table (Hit@k, Recall@k, MRR@5, nDCG@5) and the correction note for the 20 Nov scoring fix. Added the messy-query result, rescored with the fix (0.900 / 0.850, was 0.883 / 0.833).
- Step-by-step table: split the rows by judge (Haiku against the earlier round-2 judge), added the Haiku re-judged improved-RAG row, and show Verifier refusals for both the first and the current rule.
- Baseline B table: added the Partly column from the result file.
- Cost table: system names now match the README.
- Mix-up table: retitled (it covers all four policies, not only the two Niva policies), said that it is run without the policy filter, and corrected the column labels. The top-5 column is a share of passages, the rank-1 column a share of questions. The numbers do not use gold ids and are unchanged.
- Cost table (25 Nov, later): agent row 20 of 20 after the tool fix and re-run of c11, c12, c13, c18, marked as a development-set number.
- Fit reports: added the "quotes found in the policy file" check. Limitations now match the README.
