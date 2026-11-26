# Care Classic (Care Health): fit report for P4: Mr Sharma (62) and Mrs Sharma (60), Mr Sharma has type 2 diabetes, Delhi

_Decision support on public policy documents. This is not insurance advice._ Report date 2026-11-19.

## 1. Profile and assumptions

- Insured: ages 62, 60, city Delhi, family floater, sum insured Rs 10,00,000.
- Stated needs: Rs 10 lakh cover; how long before diabetes-related care is covered; any co-pay (eval/personas.md).
- Premiums are the rate-chart base-plan premiums, tax-exclusive, 1 year unless a term is shown. GST on individual and floater health premiums is exempt from 22 Sept 2025 (project rules config), so none is added. Riders and optional benefits are not priced.
- Hospital bills in section 3 are **illustrative inputs** chosen for this project, not figures from any document. They assume the room taken is a Single Private A/C Room (the persona names no room); only Care's room rule uses this.
- Document version: UIN CHIHLIP26048V022526 (wording, CIS and rate chart for this policy must carry the same UIN; Aspire's CIS has a different UIN and is not used).

## 2. Needs checklist

**d1. Diabetes-related claims: pre-existing disease waiting period** — _covered with conditions_

36 months (all (base policy)); 24 months (if the Optional Cover reducing the PED wait period is chosen); diabetes is mentioned in the clauses listed below (a mention is not necessarily a waiting-period rule: read the context).

- `care_classic:wording:4.Excl01` p16: "until the expiry of 36 months of continuous coverage after the date of inception of the first policy with insurer."
- `care_classic:wording:3.2.16` p16: "Choosing this Optional Cover reduces the applicable wait period of 36 months for Claims related to Pre- existing diseases, to 24 months."
- `care_classic:wording:3.1.1~4` p8: "Diabetes Mellitus and Diabetes Insipidus;"
- `care_classic:wording:3.2.10` p14: "Notwithstanding anything to the contrary in the Policy, If Insured Person has PED (Pre-Existing Disease) related to Diabetes/ Hypertension/ Hyperlipidimia/ Asthma at the time of issuance of first Policy with the Company, then by choosing this Optional Benefit,"
- related clause (retrieved): `care_classic:wording:4.Excl01` p16: "(i) Pre-Existing Diseases:"
- related clause (retrieved): `care_classic:wording:3.2.10` p14: "Notwithstanding anything to the contrary in the Policy, If Insured Person has PED (Pre-Existing Disease) related to Diabetes/ Hypertension/ Hyperlipidimia/ Asthma at the time of issuance of first Policy with the Company, then by choosing this Optional Benefit,"
- related clause (retrieved): `care_classic:wording:4.Excl02~1` p16: "If any of the specified disease/procedure falls under the waiting period specified for pre-Existing diseases, then the longer of the two waiting periods shall apply."

**d2. Diabetes complications under a specific-disease waiting period** — _covered with conditions_

24 months (listed conditions, surgeries/treatments (list of specific diseases/procedures not in the p).

- `care_classic:wording:4.Excl02~1` p16: "Expenses related to the treatment of the listed Conditions, surgeries/treatments shall be excluded until the expiry of 24 months of continuous coverage"
- related clause (retrieved): `care_classic:wording:4.Excl02~1` p16: "(ii) Specific Waiting Period:"
- related clause (retrieved): `care_classic:wording:2.1.49` p5: "Specific waiting period means a period up to 36 months from the commencement of a health insurance policy during which period specified diseases/treatments (except due to an accident) are not covered."
- related clause (retrieved): `care_classic:wording:4.Excl03` p17: "(iii) 30-day waiting period- Code- Excl03 a."

**d3. Co-payment for senior entry ages** — _covered with conditions_

20% per Claim (first policy issued with entry age 61 years or above (eldest insured for floater)).

- `care_classic:wording:3~2` p7: "20% per Claim (over"
- related clause (retrieved): `care_classic:wording:3.2.3` p13: "If this Optional Benefit is opted then, the mandatory co- payment of 20% which is applicable to Insured Person whose entry age is 61 Years or above shall be waived off."
- related clause (retrieved): `care_classic:wording:Annexure III` p32: "Note: The below is a Non-exhaustive list of Network Hospitals under Smart Select optional cover. Please check the latest & complete list of Network Hospitals on https://www.careinsurance.com/smart-select-network-locator.html Fortis Hospital Ltd.-Wockhardt No 1"
- related clause (retrieved): `care_classic:wording:3.2.1` p12: "(i) If the Insured Person takes Medical Treatment in hospitals other than those listed in Annexure – III to the Policy Terms and Conditions, then the Policyholder/Insured Person shall bear a Co- Payment of 20% on each and every Claim arising in such regard, wh"

**d4. Rs 10 lakh sum insured on a floater for two seniors** — _covered_

Rs 10,00,000 is a sum-insured option in the rate chart (page 1; family-floater grids only, no individual grid); the premium for this profile is not stated, because the documents do not say which member's age prices a floater.

- rate chart, page 1
- related clause (retrieved): `care_classic:wording:3.2.7` p13: "Accidental Hospitalization In case any Claim is made for Emergency Care of any Injury due to an Accident during the Policy Period, the Company shall automatically provide an additional Sum Insured equal to the Sum Insured for In-patient Care for that Insured P"
- related clause (retrieved): `care_classic:wording:3.1.3~2` p10: "(vi) If the Insured Persons in the expiring policy are covered on a Floater basis and such Insured Persons renew their expiring Policy with the Company by splitting the Floater Sum Insured in to 2 (two) or more Floater, then the No Claims Bonus of the expiring"
- related clause (retrieved): `care_classic:wording:3~1` p6: "The maximum, total and cumulative liability of the Company in respect of an Insured Person for any and all Claims arising under this Policy during the Policy Year shall not exceed the Sum Insured as mentioned in the policy schedule against that benefit for tha"

**d5. Room-rent limit** — _covered with conditions_

1% of the Sum Insured per day of Hospitalization (when Policy Schedule states 'up to 1% of the Sum Insured per day'); Single Private AC Room (when Policy Schedule states 'Single Private AC Room' as eligible Room Category); ratable proportion of Associate Medical Expenses borne by insured if higher room chosen (room taken higher than eligible Room Category / Room Rent).

- `care_classic:wording:3.1.1~5` p9: "limited to 1% of the Sum Insured per day of Hospitalization."
- `care_classic:wording:3.1.1~5` p9: "ii. Single Private AC Room If the Policy"
- related clause (retrieved): `care_classic:wording:3.2.4` p13: "Notwithstanding anything to the contrary in the Policy, by choosing this Optional Benefit, the Company agrees to upgrade the eligibility of Room Rent / Room Category from '1% of SI per day' to 'Single Private AC Room', similarly ICU Charges limit from '2% of S"
- related clause (retrieved): `care_classic:wording:3.1.1~5` p9: "If the Insured Person is admitted in a Hospital room where the Room Category opted or Room Rent incurred is higher than the eligible Room Category/ Room Rent as specified in the Policy Schedule, then, I."
- related clause (retrieved): `care_classic:wording:2.2.24` p6: "Single Private AC Room means an air conditioned room in a Hospital where a single patient a l o n g w i t h the attendant is accommodated and which has an attached toilet (lavatory and bath)."

**d6. Initial waiting period before claims start** — _covered with conditions_

30 days (all; not applicable for accident claims or if Insured Person has Continuous Coverage for m).

- `care_classic:wording:4.Excl03` p17: "Expenses related to the treatment of any illness within 30 days from the first policy commencement date shall be excluded except claims arising due to an accident, provided the same are covered."
- related clause (retrieved): `care_classic:wording:4.Excl02~1` p16: "(ii) Specific Waiting Period:"
- related clause (retrieved): `care_classic:wording:4.Excl03` p17: "(iii) 30-day waiting period- Code- Excl03 a."
- related clause (retrieved): `care_classic:wording:2.1.49` p5: "Specific waiting period means a period up to 36 months from the commencement of a health insurance policy during which period specified diseases/treatments (except due to an accident) are not covered."

**d7. Renewal available at older ages** — _covered with conditions_

Ordinarily renewable except on grounds of established fraud, non-disclosure or misrepresentation.

- `care_classic:wording:5.1.10` p21: "The policy shall ordinarily be renewable except on"
- related clause (retrieved): `care_classic:wording:5.1.10` p21: "The policy shall ordinarily be renewable except on grounds of established fraud, or non-disclosure or misrepresentation by the insured person."
- related clause (retrieved): `care_classic:wording:2.1.42` p5: "Renewal means the terms on which the contract of insurance can be renewed on mutual consent with a provision of grace period for treating the renewal continuous for the purpose of gaining credit for pre- existing diseases, time-bound exclusions and for all wai"
- related clause (retrieved): `care_classic:wording:3.1.7` p12: "This benefit is payable only once at every block of 3 years subject to policy renewal."

**d8. Pre- and post-hospitalisation cover** — _covered_

60 days (pre-hospitalization (prior to admission)); 90 days (post-hospitalization (after discharge)).

- `care_classic:wording:3.1.1~1` p7: "period of 60 days immediately prior to the"
- `care_classic:wording:3.1.1~2` p8: "period of 90 days immediately after the"
- related clause (retrieved): `care_classic:wording:2.1.39` p5: "Post-hospitalization Medical Expenses means Medical Expenses incurred during pre-defined number of days immediately after the Insured Person is discharged from the Hospital provided that: i. Such Medical Expenses are incurred for the same condition for which t"
- related clause (retrieved): `care_classic:wording:3~3` p7: "6. Admissibility of a Claim under Benefit “In-patient Care and/or Day Care Treatment” is a pre-condition to the admission of a Claim under Pre-hospitalization Medical Expenses and Post - hospitalization Medical expenses, Organ Donor Cover, Ambulance Cover, Com"
- related clause (retrieved): `care_classic:wording:3~2` p7: "The Co-payment proportion (if applicable) shall be borne by the Insured Person on each Claim which will be applicable on Benefit namely In- patient Care, Day Care Treatment, Pre Hospitalization Medical Expenses and Post Hospitalization Medical Expenses, AYUSH"

## 3. Costs

### Premium (1 year, tax-exclusive)

| variant | 1-year premium | 3-year premium | rate-chart cell |
|---|---|---|---|
| base | not stated: the document does not state which member's age prices a floater | not stated: the document does not state which member's age prices a floater | — |

If the eldest member's age is assumed (the document does not say which age prices a floater): 1-year Rs 53,006, 3-year Rs 1,49,742. This is an assumption, not a document fact.


### Out of pocket for illustrative hospital bills

**S1. Diabetes-related admission 12 months after the start, 4 nights (pre-existing disease).** Bill Rs 2,00,000 (4 nights; room Rs 24,000).

- Result: the claim is **not payable**: insurer pays Rs 0, person pays Rs 2,00,000.
  - initial waiting period (passed): policy age 365 days >= 30 days: passed — `care_classic:wording:4.Excl03` p17: "Expenses related to the treatment of any illness within 30 days from the first policy commencement date shall be excluded except claims arising due to an accident, provided the same are covered."
  - pre-existing waiting period (excluded): 12 months of cover, 36 required — `care_classic:wording:4.Excl01` p16: "until the expiry of 36 months of continuous coverage after the date of inception of the first policy with insurer."

**S2. The same admission 40 months after the start.** Bill Rs 2,00,000 (4 nights; room Rs 24,000).

- Result: insurer pays Rs 1,60,000, person pays Rs 40,000.
  - initial waiting period (passed): policy age 1218 days >= 30 days: passed — `care_classic:wording:4.Excl03` p17: "Expenses related to the treatment of any illness within 30 days from the first policy commencement date shall be excluded except claims arising due to an accident, provided the same are covered."
  - pre-existing waiting period (passed): 40 months >= 36: passed — `care_classic:wording:4.Excl01` p16: "until the expiry of 36 months of continuous coverage after the date of inception of the first policy with insurer."
  - room rent (within limit): eligible room is a Single Private A/C Room (CIS summary); the room taken ('single private ac') is at or below it — `care_classic:cis:all~11` p9: "Single Private A/C Room (SI>=5Lac)" (from the CIS summary (wording prevails))
  - deductible (not applicable): no deductible (optional benefit; none supplied)
  - co-payment (applied): 20% co-payment on the admissible amount (assessed after room rent and deductible, as in Care 6.1.6 / Reassure 7.4) — `care_classic:wording:3~2` p7: "is 61 Years or above, such Insured Person or all Insured Person (in case of Floater) shall bear a Co-payment of 20% per Claim"
  - sum insured cap (within limit): within the Rs 1,000,000 sum insured left — `care_classic:wording:3~1` p6: "shall not exceed the Sum Insured as mentioned in the policy schedule"

**S3. Other illness 6 months after the start, 3 nights (not pre-existing).** Bill Rs 1,00,000 (3 nights; room Rs 30,000).

- Result: insurer pays Rs 80,000, person pays Rs 20,000.
  - initial waiting period (passed): policy age 183 days >= 30 days: passed — `care_classic:wording:4.Excl03` p17: "Expenses related to the treatment of any illness within 30 days from the first policy commencement date shall be excluded except claims arising due to an accident, provided the same are covered."
  - room rent (within limit): eligible room is a Single Private A/C Room (CIS summary); the room taken ('single private ac') is at or below it — `care_classic:cis:all~11` p9: "Single Private A/C Room (SI>=5Lac)" (from the CIS summary (wording prevails))
  - deductible (not applicable): no deductible (optional benefit; none supplied)
  - co-payment (applied): 20% co-payment on the admissible amount (assessed after room rent and deductible, as in Care 6.1.6 / Reassure 7.4) — `care_classic:wording:3~2` p7: "is 61 Years or above, such Insured Person or all Insured Person (in case of Floater) shall bear a Co-payment of 20% per Claim"
  - sum insured cap (within limit): within the Rs 1,000,000 sum insured left — `care_classic:wording:3~1` p6: "shall not exceed the Sum Insured as mentioned in the policy schedule"

- Order of calculation and assumptions: months are compared with days as 1 month = 30.4375 days

### Watch-outs

- **Initial waiting:** 30 days (all; not applicable for accident claims or if Insured Person has Continuous Coverage for m) — `care_classic:wording:4.Excl03` p17
- **Pre-existing disease waiting:** 36 months (all (base policy)); 24 months (if the Optional Cover reducing the PED wait period is chosen) — `care_classic:wording:4.Excl01` p16
- **Specific-disease waiting:** 24 months (listed conditions, surgeries/treatments (list of specific diseases/procedures not in the p) — `care_classic:wording:4.Excl02~1` p16
- **Maternity waiting:** 24 month (Optional Benefit: Maternity and New Born Baby cover; starts from Policy Start Date or age ) — `care_classic:wording:3.2.14~1` p15
- **Exclusion codes extracted:** Excl02 (`4.Excl02~1`), Excl03 (`4.Excl03`), Excl11 (`4.Excl11`). This is the list found by the extraction, not a complete exclusion list; read section 'Exclusions' in the wording.
- **Sub-limits:** Total Knee Replacement (Optional Benefit with sub-limits and premium discount; amount per Policy Schedule); Hernia surgery (all types) (same Optional Benefit); Hysterectomy (same Optional Benefit); Surgeries for Benign Prostate Hypertrophy (BPH) (same Optional Benefit) (amounts for some items are only in the Policy Schedule)
- **Co-payment triggers:** 20% per Claim (first policy issued with entry age 61 years or above (eldest insured for floater)); 20% mandatory co-payment waived off if the Optional Benefit is opted (entry age 61 Years or above, with the waiver Optional Benefit); 20% on each and every Claim (treatment in hospitals not listed in Annexure III (discount Optional Benefit))

## 4. Side-by-side

See `reports/P4__comparison.md` for all four policies.

## 5. Limits of this report

- Only what the four public documents state is used; a value that lives in the Policy Schedule is shown as not stated.
- The extraction of parameters was gated for verbatim quotes, but a quote can be correct and its reading still wrong: check the cited page before relying on a line.
- No claim about the 'best' policy is made.
- Decision support on public policy documents. This is not insurance advice.

