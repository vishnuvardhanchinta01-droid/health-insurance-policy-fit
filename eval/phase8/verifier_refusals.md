# Verifier refusals on the ladder (R1, R2): reasons, review of 6 R2 answers, fix, before and after

Data: eval/phase7/ladder_runs.jsonl (cached answers, no LLM). Re-run: scripts/phase8/verifier_rerun.py -> eval/phase8/verifier_rerun.csv. The old Verifier is kept as scripts/verify/verifier_v1_before_fix.py and reproduces the recorded refusals exactly (15 and 8).

## Reasons before the fix (answers refused; one answer can have several reasons)
| rung | refused | (a) citation not retrieved | (b) quote not verbatim | (c) figure not in tool output or text |
|---|---|---|---|---|
| R1 | 8 | 0 | 5 answers (8 spans) | 3 answers (5 figures) |
| R2 | 15 | 0 | 13 answers (26 spans) | 2 answers (2 figures) |

## Six refused R2 answers read against the retrieved chunks
1. final-tata-04-q1: FALSE ALARM. Quote pairing: the short quoted word "associated" (under 12 characters) shifted the regex pairing, so the text BETWEEN two quotes was checked as a quote. The real quotes are verbatim.
2. final-tata-05-q2: MOSTLY FALSE ALARM. Two quotes are correct but the Tata text layer interleaves columns ("Within 24 hours of the Insured Person's / be made and that treatment requires} admission"). The third ("within 24 hours after the treatment or Hospitalisation") sits in an OCR chunk with split words ("treat ment", "co nsultation"); still refused, correctly strict under the project rule not to quote OCR text without checking the page.
3. final-care-02-q2: FALSE ALARM. Same pairing shift, from the quoted word "listed".
4. final-aspire-02-h: FALSE ALARM. Annexure I is a table; the row "HOSPITALISATION FOR / EVALUATION/ DIAGNOSTIC ... PURPOSE" is interleaved with other columns and written with "/ " spacing.
5. final-tata-02-q1: FALSE ALARM. "15 days" for the monthly grace period; the wording says "fifteen days" in words.
6. final-reassure-01-h: FALSE ALARM. Rs 2,00,000 is the customer's own figure from the question, which the Verifier did not receive.
Correct refusals seen while checking the rest: R1 final-reassure-01-q1 (the model multiplied 3 x 800 = 2,400 and 3 x 1,000 = 3,000: arithmetic by the model, against the hard rule), R1 final-aspire-02-q1 ("three weeks is about 21 days"), R2 final-ns-01 (quotes an annexure title that is not in the retrieved text).

## Fix (scripts/verify/verifier.py; 7 new tests in tests/verify/test_verifier.py, 20/20 pass)
Quotes paired in order; a quote that is not contiguous still passes if its words appear in order in one chunk within its own length + 12 words (planted wrong-word quotes still fail); NFKC (ligatures), soft hyphens, spaces around "/"; number words (fifteen, thirty) as digits in the evidence; "5 lakh" without a rupee sign as a rupee amount in the evidence; figures typed in the customer's question are accepted (question passed by ask_policy and the agent). Indian digit grouping and "lakh" in the answer were already handled and are now tested.

## Refusals per rung (65 answers each), before -> after on the cached answers
| rung | before | after |
|---|---|---|
| R0c | 3 | 0 |
| R1 | 8 | 2 |
| R2 | 15 | 2 |
| R3 | 15 | 2 |
| R1a | 9 | 3 |
Remaining R1: the two model-arithmetic answers (correct refusals). Remaining R2: tata-05-q2 (OCR split words) and ns-01 (title not retrieved). With the first fix R2 tied R1 (2 = 2); with the tightened rule (section below) R2 has more refusals than R1, so R1 is the default and the composer is an optional plain-language mode. Caveat: the relaxed quote check is a judgement call; it accepts quotes with words dropped relative to a chunk (ellipsis-like) but not quotes with a word changed or added. The earlier ladder judgements were made on the same answers and are unchanged; only the refusal counts change.

## Update: tightened rule
Superseded by the README/REPORT Verifier section: with v3 (skips of at most 3 words, never over a negation or qualifier) the refusals are R1 3, R2 5, so R2 no longer ties R1 and R1 became the default.
