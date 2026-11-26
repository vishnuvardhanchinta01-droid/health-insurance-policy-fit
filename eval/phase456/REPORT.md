# Phase 4 to 6 report (parameters, cost engine, fit reports)
Date 2026-11-19. Decision support on public policy documents; not insurance advice. No API calls were made by scripts; three agent calls were used (1 cell check, 2 report checkers).

## 1. Premium status per policy (persona profiles: P2 31+29 Hyderabad, P4 62+60 Delhi, Rs 10 lakh floater, tax-exclusive 1 year)
| policy | status | note |
|---|---|---|
| Tata Medicare Plus | stated | per-person rates in 6 deductible variants; floater = sum of persons x 0.80 (2 members); the chart's own illustrations A, B, C reproduced exactly (5,181 / 5,699 / 11,140). P2 1-year Rs 1,928 (20 lakh deductible) to 7,862 (2 lakh); P4 Rs 6,532 to 27,771. Not like-for-like with the others. |
| Care Classic | **not stated** | the wording and chart do not say which member's age prices a floater; no individual grid. With the eldest-age assumption (flagged): P2 Rs 11,269, P4 Rs 53,006 (Zone 1 +35%). |
| Niva Bupa ReAssure | stated | eldest member (wording 8.16); P2 Rs 18,486 (zone 2), P4 Rs 71,802 (zone 1); 1-year only, multi-year not stated. |
| Niva Bupa Aspire | stated | four variants; P2 Rs 10,995 (gold+, zone 3) and up; P4 Rs 45,880 to 53,937; 1-year only; chart includes an unquantified new-business discount. |

## 2. Parameters (data/params, 24 fields per policy)
| policy | stated | conditional | in_table (schedule) | not_stated |
|---|---|---|---|---|
| Tata | 11 | 5 | 1 | 7 |
| Care | 13 | 7 | 3 | 1 |
| ReAssure | 11 | 6 | 0 | 7 |
| Aspire | 9 | 9 | 3 | 3 |
- Verbatim-quote gate: 148 entries, 0 failures on the first pass (100%). Gate proves a quote exists in the chunk, not that the reading is right.
- Blind second extraction vs main, on the sampled fields that have a blind output: Tata 10/10, Care 11/12, ReAssure 4/4, Aspire 4/9; total 29/35. 13 of the 48 sampled fields have no blind output (the blind agents never wrote those files), so the number is on 35 fields, not 48. Of the 6 disagreements, 4 are word-vs-digit or number-match artifacts ("thirty" vs 30, "2 hours"); real ones: Care no_claim_bonus (blind added the Rs 49/99 price of an optional discount) and Aspire maternity wording (variant-dependent). Details: eval/phase456/params_disagreements.csv.
- **Extraction miss found late:** the reports' checker agent caught that ReAssure pre/post-hospitalisation days were recorded "not stated" because the extraction input lacked chunks 4.6 and 4.7. The wording says 60 days before and 180 days after. Corrected through data/params/corrections_phase456.json (data/params/niva_reassure.json is unchanged; the reports apply the correction). No other field has a "not in the chunks" note; other misses of this kind cannot be ruled out outside the sampled fields.

## 3. Cost engine (scripts/cost)
- Tests: premium 32/32, out-of-pocket 35/35 (67 cases, hand-computed, arithmetic in comments; 5+ per policy; edge cases: bill below deductible, room rent above cap, waiting period not over, sum insured exhausted, missing parameter, floater, maternity), citations 33/33. All pass.
- Rate-table round trip against PDF text: all 24,848 parsed cells found in their row in the right column order (Tata 432, Care 700, ReAssure 4,356, Aspire 19,360). Reverse direction: 22 PDF rows have no CSV match, all explained (20 Care rider-table rows not modelled, 2 Tata illustration lines); 36 ReAssure rows duplicate other pages. The round trip does not prove which zone/family block a row sits in; the agent check covers that.
- Agent cell check on page images (10 random cells, blind): 9/10. The miss (Tata 20 lakh deductible, 1 crore column) was the agent reading the 10-lakh column (1,573); the CSV value 3,906 is the 1-crore cell in the PDF text. Agent error, not a data error.
- Rules the documents leave open stay unresolved and are listed: Care/Aspire/ReAssure room-rent limits (Policy Schedule), ReAssure pro-rating formula, Tata room rent and co-payment, Aspire variant-specific waiting periods and maternity.

## 4. Fit reports (reports/, 10 md + 2 html; eval/phase456/report_sanity.csv has 160 lines for hand checking)
- Programmatic: chunk ids exist 164/164; quotes verbatim 318/318; rupee figures equal engine outputs 203/203; disclaimer in 10/10.
- Checker agents (one per persona comparison): 137 statements checked, 20 flags (14.6%). Triage: 15 real defects, 5 false alarms. Of the real ones, 14 were fixed and the reports rebuilt: Tata "lowest is the 2 lakh deductible variant" was wrong (it is the 20 lakh one); rate-chart page numbers did not match the cell used; ReAssure room-rent "not stated" ignored the 7.4 pro-rating clause; Aspire's INR 20,000 maternity example shown as a limit; Aspire optional/pharmacy co-payments shown as the senior co-payment; the diabetes mention wording; the ReAssure hospitalisation days. One is open: ReAssure renewal cell repeats the extractor's parenthetical "(no maximum age stated)", which the cited clause does not say. False alarms: 4 were figures the checker was not given (3-year premiums and the flagged Care assumption), 1 was the eldest-age note whose clause was not in its input. After the fixes the programmatic checks were re-run; the agents were not re-run (call limit).
- P2 (Rahul and Meera, maternity): lowest stated 1-year premium Tata Rs 1,928 (20 lakh deductible, not like-for-like); among the others Aspire from Rs 10,995, ReAssure Rs 18,486, Care Rs 11,269 only under the eldest-age assumption. Care answers 8 of 8 checklist lines (maternity is an optional benefit, 24-month wait, amount only in the schedule); Tata and ReAssure exclude maternity (Excl18).
- P4 (Mr and Mrs Sharma, diabetes): lowest stated Tata Rs 6,532 (20 lakh deductible); Aspire from Rs 45,880, ReAssure Rs 71,802, Care Rs 53,006 under the assumption. Care and Aspire answer 8 of 8 lines; Care has a stated 20% co-payment for entry age 61+; pre-existing waiting is 36 months in Tata, Care and ReAssure, and Aspire's is 12/24/36 by variant (mapping not in the documents). In the 12-month diabetes scenario Tata, Care and ReAssure pay nothing.

## 5. Skipped, failed, changed
- Care floater premium is "not stated" by design; an assumed figure is shown separately and labelled.
- Hospital bills in the scenarios are illustrative inputs, not document facts.
- Blind agreement covers 35 of 48 sampled fields (13 outputs missing); not repeated (no new agents allowed in step 1b).
- ReAssure hospitalisation-days correction added via a corrections file; main params file not edited.
- Multi-year premium only for Tata and Care; riders and add-on premiums not modelled; GST exempt rule comes from the project config, not from the documents.

## 6. Files
scripts/params/blind_agreement.py; scripts/cost/{rules_config,premium,oop,rate_roundtrip,cell_check_prep}.py; scripts/report/{personas,build_reports,check_reports}.py; tests/cost/{test_premium,test_oop,test_citations}.py; data/params/corrections_phase456.json; reports/*; eval/phase456/{params_disagreements.csv,params_agreement.json,rate_roundtrip.json,cell_check.csv,report_sanity.csv,report_claims.json,report_checks.json,report_summary.json,REPORT.md}; data/agent_io/phase456/{cellcheck,report_check}/.

## Cleanup (C1 to C5, 2026-11-19)
- C1 not_stated audit: 18 fields audited (frozen hybrid retriever top 5 plus whole-policy scan; wording chunks only, no CIS chunks exist in data/parsed/chunks). 5 rows flagged in the top 5, 9 with scan hits, all read. Misses confirmed and corrected in data/params/corrections_phase456.json: niva_reassure pre/post hospitalisation days (4.6, 4.7), niva_aspire icu_limit (4.1.18, p14: ICU paid up to Sum Insured). 4 judgement calls left open: eval/phase456/not_stated_open.md. Details: eval/phase456/not_stated_audit.csv.
- C2 ReAssure renewal cell reworded to what clause 8.3 says ("This clause gives no maximum renewal age"). Programmatic checks after rebuild: chunk ids 164/164, quotes 318/318, figures 203/203, disclaimer 10/10.
- C3 Out of pocket display (scripts/report/oop_display.py): a non-exact result now reads "Depends on your Policy Schedule: <missing values>. Best case, if none of these limits applies: insurer pays X, you pay Y". tests/cost: display 7/7, premium 32/32, oop 35/35, citations 33/33.
- C4 Checker re-run (input: scripts/report/make_check_input.py; output: data/agent_io/phase456/report_check_after): 10 flags on 108 statements (P2 6/48, P4 4/60), before 20 on 137. The renewal flag is gone. Remaining flags are the same kind as before: 3-year and assumed-age premiums (not in the rebuilt engine_lines input), "floater discount" and "eldest member" notes, and the Care "priced cell on page 1" need line. Not yet triaged or fixed.

## Cleanup 2 (D1 to D7, 2026-11-19)
- D1 CIS audit (scripts/params/audit_cis.py, eval/phase456/cis_audit.csv): 34 items (not_stated fields plus engine unresolved items) over the four CIS files, 102 rows, 48 loosely flagged, relevant chunks read. 9 entries added to data/params/corrections_cis_phase456.json (all quotes verbatim): Care room limit and ICU limit by Sum Insured (p9), Care cashless notice 48 h (p10), Care sum-insured options (p1), ReAssure co-payment NA and deductible NA (p8), Aspire room type capping (information only, the CIS has another UIN). Tata: nothing new.
- D2 The engine (scripts/cost/oop.py) and the reports use these values; CIS-derived lines are labelled "from the CIS summary (wording prevails)" with the page. Personas assume a Single Private A/C room.
- D3 Tata and Care sum_insured_options are in_table (rate chart pages); the other three open items are recorded in not_stated_open.md.
- D4 scripts/cost/validate.py: wrong inputs raise InputError (copay_pct=20 now fails with a clear message).
- D5 Flags triaged (eval/phase456/checker_flags_triage.md): 3 real (fixed), 7 artefacts, 0 open. Not re-run with agents.
- Tests: tests/cost validation 10/10, CIS 10/10, display 7/7, premium 32/32, out-of-pocket 35/35 (one expectation changed: ReAssure ambulance case is now exact), citations 33/33. Report checks: chunk ids 174/174, quotes 332/332, figures 203/203, disclaimer 10/10.
