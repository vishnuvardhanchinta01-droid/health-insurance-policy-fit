# Health Insurance Policy-Fit

**Verified RAG for Indian health insurance: answers cite the exact policy clause, premiums are computed in code, and anything it can't verify is held back.**

**At a glance**

- Four real policies (Tata AIG, Care, two Niva Bupa plans): 12 public documents parsed, OCR'd where scanned, and chunked at clause level.
- Hybrid BM25 + embedding retrieval with HyDE: Hit@5 0.983 and MRR@5 0.884 on the 59 answerable final-set questions.
- 83% answer accuracy on the 65-question final set, against 57% for an improved RAG baseline. It also abstains correctly on all 6 unanswerable questions.
- A plain-code Verifier checks every citation and figure against the source. It caught 40 of 40 planted errors with no false flags on 10 controls.
- A cost engine and tool-calling agent get 20 of 20 rupee figures exact, against 8 of 20 for an LLM alone.

Reads real health-insurance policy wordings and rate charts, answers a question with the exact clause or says "not stated", and prices a person's profile in rupees with plain code instead of model arithmetic. It is measured against plain-LLM and RAG baselines on the same questions.

This is decision support on public documents, not insurance advice. All personas are synthetic. Demo script: `docs/DEMO_SCRIPT.md`.

## 1. Quick start

Replay six recorded questions (no key, no network; the screen says RECORDED RUN):

    PYTHONPATH=scripts .venv/bin/streamlit run scripts/app/replay_demo.py

Live app (uses a local Claude login):

    LLM_PROVIDER=claude_cli LLM_MAX_CALLS=<current count + 70> PYTHONPATH=scripts .venv/bin/streamlit run scripts/app/app.py

`LLM_MAX_CALLS` is a safety cap on model calls; set it above the count in `eval/phase7/usage.csv`. A clause question takes about 10 s, a four-policy question about 40 s.

Tests (no LLM calls, no network):

    .venv/bin/python -m pytest -q                  # everything, about 10 minutes
    .venv/bin/python -m pytest -q -m "not slow"    # about 1 minute

## 2. How it works

Four policies, each with one set of documents that share the same UIN (wording, customer information sheet, rate chart): Tata AIG MediCare Plus, Care Classic, Niva Bupa ReAssure and Niva Bupa Aspire. Two are from one insurer on purpose, to test policy mix-ups. The wordings are split into clause-level chunks tagged with policy, section and page (Tata's scanned wording is re-read with OCR).

![Architecture: question to answer screen. Blue boxes call a language model, white boxes are plain code, the green box is data built offline, dashed red boxes are safe fallbacks.](docs/architecture.png)

1. **Analyzer and router.** One LLM call works out the question type, the policy, and any missing profile details (age, city, sum insured). Plain code then decides whether to ask a clarifying question, and sends clause questions to retrieval and cost, fit and comparison questions to the agent. The app keeps the last 5 turns, so a follow-up like "and the co-payment?" stays on the same policy.
2. **HyDE and retrieval.** The model first writes a hypothetical clause that would answer the question, and that clause is used as the search query, so a casual question matches the policy's legal wording. Search is hybrid BM25 plus embeddings (bge-small) with rank fusion, chunk titles and cross-reference expansion, restricted to one policy in the index, top 5 passages.
3. **Composer.** The model writes the answer from the retrieved passages only and must cite chunk ids, or say "not stated".
4. **Agent and cost engine.** Cost, fit and comparison questions go to an agent that may make at most six calls to plain-code tools over the verified rate tables: premium by age band, sum insured, zone, tenure and family type; out-of-pocket; multi-year cost; break-even; clause search (the same HyDE retrieval). All arithmetic happens in the cost engine.
5. **Verifier.** Plain code checks that every cited chunk was retrieved, that quoted text matches the document, and that each figure appears in the chunk its sentence cites, and that an answer built from passages cites at least one of them. Anything it cannot confirm goes to a review queue instead of the user.
6. **Repair loop (optional).** When the Verifier refuses an answer, the Composer can be re-run with the Verifier's reasons; anything still failing goes to the human review queue. It is off for every reported number.

Two rules run through the design: every rupee figure comes from a tool, never from the model, and a wrong answer is worse than an honest "not stated".

## 3. Evaluation design

**Questions.** 121 questions over the four policies. Each was written by an independent writer that saw only a section neighbourhood (an anchor chunk plus at most 8 linked chunks), and checked by a second agent that answered it first; unclear questions were dropped. 56 questions were used for every design decision. The other 65, the **final set** (59 answerable, 6 not stated), give the reported numbers. For the comparison with the long-context baseline, a fixed **30-question subset** of the final set is used.

**Metrics.** **Hit@5** is the share of questions with a supporting chunk in the top 5; **MRR@5** rewards ranking it first. Each answer is judged *correct*, *partly correct* or *wrong*, or the system abstains ("not stated"), which is *right* only when the policy is silent. **Accuracy** = (correct + rightly abstained) / questions. The judge is Claude Haiku, blind to the system.

## 4. Results

### 4.1 Retrieval (59 answerable final questions)

| system | Hit@1 | Hit@5 | MRR@5 |
|---|---:|---:|---:|
| Keyword search (BM25) | 0.220 | 0.576 | 0.354 |
| Embedding search (bge-small) | 0.288 | 0.593 | 0.387 |
| Hybrid + chunk titles + cross-references | 0.305 | 0.661 | 0.430 |
| **Final system: HyDE query + hybrid retrieval** | **0.831** | **0.983** | **0.884** |

HyDE is the biggest single gain: a supporting chunk is in the top 5 for 98% of questions and ranked first for 83%.

### 4.2 Answers (all 65 final questions)

| system | correct | wrong | rightly abstained (of 6) | wrongly abstained | accuracy |
|---|---:|---:|---:|---:|---:|
| LLM alone, no documents | 0 | 0 | 6 | 59 | 9% |
| Improved RAG (hybrid search, policy filter) | 31 | 0 | 6 | 20 | 57% |
| **Final system (adds HyDE)** | **48** | 4 | **6** | **0** | **83%** |

### 4.3 Against pasting the whole policy into the prompt (same 30 questions)

| system | correct | wrong | rightly abstained (of 6) | accuracy |
|---|---:|---:|---:|---:|
| Whole policy wording pasted in the prompt | 22 | 5 | 2 | 80% |
| **Final system** | 20 | **1** | **6** | **87%** |

Pasting the whole wording (about 46,000 input tokens per question) answers the most questions but makes 5 wrong claims and abstains rightly on only 2 of 6. The final system makes 1. Over three repeat runs the final system was ahead every time (88.9% against 80.0% on average), though at 30 questions the gap is not statistically significant.

### 4.4 Cost questions (20 cases)

| system | exact (within Rs 1) |
|---|---:|
| LLM alone | 8 of 20 |
| Retrieved passages, no cost engine | 18 of 20 |
| **Agent with the cost engine** | **20 of 20** |

The gold figures come from the same engine, so this checks consistency with the engine rather than independent truth.

### 4.5 Verifier

Forty errors were planted in correct answers (a dropped "not", a changed number, an opposite word, a sentence from another policy). The Verifier caught all 40 and flagged none of 10 unmodified controls.

## 5. Design decisions

- **Code does the arithmetic.** Every rupee figure comes from the cost engine; the model picks tools and explains.
- **The policy filter lives in the index, not the prompt.** Without it, 58% of retrieved passages came from the wrong policy.
- **A step stays only if it gains at least 3 correct answers.** HyDE passed and is the default.
- **Abstaining counts as part of correctness.**
- **All decisions on the 56 tuning questions,** never on the final set.

## 6. Limitations

- **Verifier.** It checks where a claim came from, not what it means: a right figure attached to the wrong benefit, or a paraphrase that reverses a clause, can still pass.
- **Same-family judge.** The judge is from the same model family as the answerer, and the questions were model-written.
- **Small samples.** 65 final questions, 6 of them unanswerable; the final set has been looked at twice.
- **Coverage.** Four policies only; no rule for dependent children, and no out-of-pocket case with a deductible.

## 7. Repository layout

    README.md               this file
    docs/                   architecture diagram, demo script, results page
    data/                   source PDFs, parsed chunks, search indexes, rate tables, parameters
    scripts/retrieval/      BM25, embeddings, hybrid search, HyDE
    scripts/app/            analyzer, composer, assistant, Streamlit apps
    scripts/agent/ cost/    agent and the cost engine
    scripts/verify/         Verifier
    scripts/eval/           question set, retrieval scoring, judge
    reports/                fit reports for four synthetic personas (P1 to P4)
    eval/                   questions, judge verdicts and result tables
    tests/                  tests per component
    log.md                  decision log

## 8. Setup

    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt

The text-extraction stack is pinned, because different pypdf versions extract different text and so different chunks. OCR needs the `tesseract` program (`brew install tesseract`); only Tata's scanned wording needs it.

Never put API keys in files or chat; keep them in environment variables.
