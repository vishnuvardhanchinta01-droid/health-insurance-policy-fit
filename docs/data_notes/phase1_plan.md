# Phase 1 plan: parse and chunk

Goal: turn the PDFs of the four evaluation policies into (a) clause chunks with labels and (b) structured rate tables plus a small rules file, and show the approach generalises to insurers it has not seen. No API credits needed. No embeddings or retrieval yet (that is Phase 2).

Policies in scope: tata_medicare_plus, care_classic, niva_reassure, niva_aspire. Parsing test bench (wording + rate chart only, never in the RAG index): abhi_activone_* now, two more insurers later.

## Outputs (all under data/parsed/, git-ignored)
- chunks/<policy_id>.jsonl : one clause chunk per line.
  Fields: chunk_id (stable: policy_id:doc_type:clause_id:p<start>), policy_id, uin, doc_type (wording|cis), section_path, clause_id, page_start, page_end, text, header_text (policy + section path, prepended for embedding).
- rates/<policy_id>.csv : long format. Columns: policy_id, uin, plan_or_variant, zone, family_type (1A, 1A1C ...), age_band, sum_insured, premium, tax_basis (exclusive), tenure_years, source_page.
- rules/<policy_id>.json : zone loadings, tenure discounts, instalment loadings, other discounts, notes (e.g. Aspire premiums already include the First Step discount).
- inventory.csv (done), parse_comparison.md, generalisation_report.md.

## Steps
1. Inventory (DONE): 294 pages, all text, headers/footers identified.
2. Parser comparison: pypdf vs pdfplumber on about 10 hard pages (Tata rate page, Care tall page, Aspire rate page, a wording page with a table, a definitions page, a CIS page). Judge: reading order, table rows/columns, header noise, clause numbers. Record verdict in parse_comparison.md. PyMuPDF is not installed; skip unless installed by the owner.
3. Rate-chart extractors, one insurer at a time, in this order: Tata (smallest), Care (tall page, rules separate from tables, check missing item 4), ReAssure (15p), Aspire (83p, largest). For each: find where column headings, plan, zone and family-type labels live; carry them into every row; write rates CSV and rules JSON.
   Sanity checks on every table: premium rises with age band; premium rises with sum insured; row and column counts match the PDF; no empty or duplicate keys; 20 cells spot-checked by eye against the PDF (owner confirms).
4. Freeze rules v1 after step 3. Log it. Everything after this is the untouched test.
5. Header and footer stripping: remove repeated lines (digits normalised), keep the UIN as metadata.
6. Wording chunker: detect numbered headings and clause ids; one chunk per clause with section path; definitions and each exclusion code as their own chunks; sub-tables (waiting periods, sub-limits) kept as one chunk each; fallback to paragraph splitting when no structure is found. CIS chunker: one chunk per numbered row of the CIS template.
7. Tests (tests/phase1/): every chunk has all labels; page numbers within range; no empty chunk; chunk_ids unique and stable across reruns; text of all chunks covers the clause text; rate tables pass the sanity checks.
8. Recall-ceiling check: for about 10 questions in eval/questions.csv, locate the answer text and confirm it sits intact inside one chunk (note the chunk_id). This also seeds the evidence column. Owner confirms.
   STATUS 2026-11-15: eval/gold_ceiling.csv written by scripts/phase1/gold_ceiling.py (10 questions, 39 fact rows, quotes verified verbatim; tests/phase1/test_gold_ceiling.py). Waiting for the owner to confirm the gold chunks.
   Report recall separately for answer chunks whose text_quality is "suspect" (fields text_quality and
   quality_reason; reasons: garble score, unverified letter-spaced run, replacement characters) and for
   the rest, so garbled source text cannot hide inside the headline number. Also split by extractor_fallback
   and by source_grade (CIS chunks are summaries, never ground truth). CIS row labels exist for Tata only.
9. Sequential generalisation test: run rules v1 untouched on insurer 4 (ABHI), record failures, fix, log. Then insurer 5, then 6. Measure: clause numbering and section path correct on 30 hand-labelled clauses; header stripping; label correctness on 20 table cells; and how many wrong tables the sanity checks flag. Expect fewer fixes per new insurer if the generic layer is good.
10. Write-up: parse_comparison.md, generalisation_report.md, log.md entry, and a one-page interview note (why clause chunking, how tables are labelled, how correctness is checked, what generalises).

## Known risks
Merged cells (Care discount block), labels outside the table (Tata), many variants/zones/family codes (Aspire), premiums that already include a discount (Aspire), tax-exclusive and annual basis, age basis, tall single pages, bilingual or rotated pages in other insurers' files.

## Done when
Four policies have chunks, rate CSVs and rules JSONs; all tests pass; owner has confirmed 20 spot-checked cells per insurer; the generalisation report exists; log.md is updated.

## Not in this phase
Embeddings, BM25/vector retrieval, reranking, any LLM call, the cost engine itself, baseline runs.
