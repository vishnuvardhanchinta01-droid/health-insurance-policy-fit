# Phase 4-6 inventory (Step 0)

Personas: `eval/personas.md` lists four (P1 to P4) and an old policy list (ABHI, Care, Tata). The prompt says "two personas" and the four build policies, so the reports use **P2 (Rahul and Meera, maternity, Rs 10 lakh floater, Hyderabad)** and **P4 (Mr and Mrs Sharma, 62 and 60, diabetes, Delhi)**: they exercise maternity, waiting periods, co-pay and senior premiums. P1 and P3 are not built (noted in the report).

| policy | rate table found | pages (rate_chart.pdf) | age bands | zones | sum insured options (Rs) | GST stated in documents | extraction status |
|---|---|---|---|---|---|---|---|
| tata_medicare_plus | yes, 6 deductible variants (2/3/5/10/15/20 lakh), per person, annual, 1 year | 1-3 (+ illustrations p3-4) | 91days-18yrs, 19-35, 36-45, 46-50, 51-55, 56-60, 61-65, 66-70, 71+ | none (one rate, "all") | 3L 5L 10L 15L 20L 25L 50L 1Cr | no ("exclusive of tax") | parsed to data/parsed/rates/tata_medicare_plus.csv (432 cells), owner-confirmed |
| care_classic | yes, Zone 3 base grid per family type; Zone 1 (+35%) and Zone 2 (+20%) are loadings | 1 (one tall page) | 18-35, 36-45, 46-50, 51-55, 56-60, 61-65, 66-70, 71-75, 76-80, 80+ | 3 | 1L 2L 3L 4L 5L 7L 10L 15L 20L 25L | no ("excluding taxes") | parsed (700 cells), owner-confirmed. **No individual (1A) grid in the chart**, only 1A1C..2A3C. Floater age basis is not stated. |
| niva_reassure | yes, base plan, per family type | 1-15 (pages 6-8 duplicate) | 00-17, 18-35, 36-40, 41-45, 46-50, 51-55, 56-59, 60, 61-65, 66-70, 71-75, 76-80, 80+ | 3 | 3L 4L 5L 7.5L 10L 12.5L 15L 20L 25L 50L 75L 1Cr | no ("excluding applicable taxes") | parsed (4356 cells), owner-confirmed. Floater age = eldest (wording 8.16). |
| niva_aspire | yes, 4 variants (gold+, diamond+, platinum+, titanium+) per family type | 2-81 | 00-17, 18-25, 26-30, 31-35, 36-40, 41-45, 46-50, 51-55, 56-60, 61-65, 66-70, 71-75, 75+ | 4 | 3L 5L 7.5L 10L 15L 20L 25L 50L 75L 1Cr | no ("excluding applicable taxes"); premiums include a "First Step" new-business discount that is not quantified | parsed (19360 cells), owner-confirmed. Floater age = eldest (wording 6.2.3). |

All four premiums are therefore reported from the tables (tax-exclusive, 1-year base plan). No policy lacks a rate table. Rider and add-on premiums are not modelled.
