# Care Classic (Care Health): fit report for P2: Rahul (31) and Meera (29), planning a child in about 2 years, Hyderabad

_Decision support on public policy documents. This is not insurance advice._ Report date 2026-11-19.

## 1. Profile and assumptions

- Insured: ages 31, 29, city Hyderabad, family floater, sum insured Rs 10,00,000.
- Stated needs: Maternity cover; Rs 10 lakh floater (eval/personas.md).
- Premiums are the rate-chart base-plan premiums, tax-exclusive, 1 year unless a term is shown. GST on individual and floater health premiums is exempt from 22 Sept 2025 (project rules config), so none is added. Riders and optional benefits are not priced.
- Hospital bills in section 3 are **illustrative inputs** chosen for this project, not figures from any document. They assume the room taken is a Single Private A/C Room (the persona names no room); only Care's room rule uses this.
- Document version: UIN CHIHLIP26048V022526 (wording, CIS and rate chart for this policy must carry the same UIN; Aspire's CIS has a different UIN and is not used).

## 2. Needs checklist

**m1. Maternity cover (delivery expenses)** — _covered with conditions_

up to amount specified against this Benefit in the Policy Schedule (Optional Benefit: Maternity and New Born Baby cover).

- `care_classic:wording:3.2.14~1` p15: "up to amount specified against this Benefit in the Policy Schedule"
- related clause (retrieved): `care_classic:wording:3.2.14~2` p15: "Maternity and New Born Baby cover' coverage amount (b) For continuous coverage under this Policy of the child of 91 days and above, an additional premium would be required to be paid."
- related clause (retrieved): `care_classic:wording:4.1` p16: "Waiting Periods:"
- related clause (retrieved): `care_classic:wording:3.2.14~1` p15: "The Company shall indemnify, through Cashless or Reimbursement Facility, for the Medical Expenses associated with Hospitalization for the delivery of a child, up to amount specified against this Benefit in the Policy Schedule, subject to the conditions specifi"

**m2. Maternity waiting period short enough for a child in about 2 years** — _covered with conditions_

24 month (Optional Benefit: Maternity and New Born Baby cover; starts from Policy Start Date or age ); compare 24 months of waiting with the plan for a child in about 24 months (it is not stated whether 'in about 2 years' means conception or delivery).

- `care_classic:wording:3.2.14~1` p15: "The delivery shall occur after the completion of the 24 month waiting period under this Benefit."
- related clause (retrieved): `care_classic:wording:3.2.14~1` p15: "(b) The delivery shall occur after the completion of the 24 month waiting period under this Benefit."
- related clause (retrieved): `care_classic:wording:3.2.14~2` p15: "Maternity and New Born Baby cover' coverage amount (b) For continuous coverage under this Policy of the child of 91 days and above, an additional premium would be required to be paid."
- related clause (retrieved): `care_classic:wording:4.1` p16: "Waiting Periods:"

**m3. Stated amount limit for maternity** — _covered with conditions_

up to amount specified against this Benefit in the Policy Schedule (Optional Benefit: Maternity and New Born Baby cover).

- `care_classic:wording:3.2.14~1` p15: "up to amount specified against this Benefit in the Policy Schedule"
- related clause (retrieved): `care_classic:wording:3.1.5` p11: "If a Claim is payable under the Policy, then the Company agrees to automatically make the re-instatement of up to the base Sum Insured unlimited times in a policy year which is valid for that Policy Year only, subject to the conditions specified below:"
- related clause (retrieved): `care_classic:wording:2.1.25` p4: "a. Medical treatment expenses traceable to childbirth (including complicated deliveries and c a e s a r e a n s e c t i o n s i n c u r r e d d u r i n g hospitalization). b. Expenses towards lawful medical termination of pregnancy during the policy period."
- related clause (retrieved): `care_classic:wording:3.2.14~1` p15: "(d) Coverage under this Benefit is not available in case the Insured Person's age is greater than 45 years at the time of Policy start date (e) Maternity Expenses incurred in connection with the voluntary medical termination of pregnancy during the first 12 we"

**m4. Rs 10 lakh sum insured on a family floater** — _covered_

Rs 10,00,000 is a sum-insured option in the rate chart (page 1; family-floater grids only, no individual grid); the premium for this profile is not stated, because the documents do not say which member's age prices a floater.

- rate chart, page 1
- related clause (retrieved): `care_classic:wording:3.2.7` p13: "Accidental Hospitalization In case any Claim is made for Emergency Care of any Injury due to an Accident during the Policy Period, the Company shall automatically provide an additional Sum Insured equal to the Sum Insured for In-patient Care for that Insured P"
- related clause (retrieved): `care_classic:wording:3~1` p6: "The maximum, total and cumulative liability of the Company in respect of an Insured Person for any and all Claims arising under this Policy during the Policy Year shall not exceed the Sum Insured as mentioned in the policy schedule against that benefit for tha"
- related clause (retrieved): `care_classic:wording:3~2` p7: "Additional Sum Insured for Accidental Hospitalization, Optional Benefit:"

**m5. Initial waiting period before claims start** — _covered with conditions_

30 days (all; not applicable for accident claims or if Insured Person has Continuous Coverage for m).

- `care_classic:wording:4.Excl03` p17: "Expenses related to the treatment of any illness within 30 days from the first policy commencement date shall be excluded except claims arising due to an accident, provided the same are covered."
- related clause (retrieved): `care_classic:wording:4.Excl02~1` p16: "(ii) Specific Waiting Period:"
- related clause (retrieved): `care_classic:wording:4.Excl03` p17: "(iii) 30-day waiting period- Code- Excl03 a."
- related clause (retrieved): `care_classic:wording:2.1.49` p5: "Specific waiting period means a period up to 36 months from the commencement of a health insurance policy during which period specified diseases/treatments (except due to an accident) are not covered."

**m6. Pre-existing disease waiting period** — _covered with conditions_

36 months (all (base policy)); 24 months (if the Optional Cover reducing the PED wait period is chosen).

- `care_classic:wording:4.Excl01` p16: "until the expiry of 36 months of continuous coverage after the date of inception of the first policy with insurer."
- `care_classic:wording:3.2.16` p16: "Choosing this Optional Cover reduces the applicable wait period of 36 months for Claims related to Pre- existing diseases, to 24 months."
- related clause (retrieved): `care_classic:wording:4.Excl02~1` p16: "(ii) Specific Waiting Period:"
- related clause (retrieved): `care_classic:wording:4.Excl01` p16: "(i) Pre-Existing Diseases:"
- related clause (retrieved): `care_classic:wording:2.1.37` p4: "Pre-existing Disease means any condition, ailment, injury or disease i."

**m7. Room-rent limit** — _covered with conditions_

1% of the Sum Insured per day of Hospitalization (when Policy Schedule states 'up to 1% of the Sum Insured per day'); Single Private AC Room (when Policy Schedule states 'Single Private AC Room' as eligible Room Category); ratable proportion of Associate Medical Expenses borne by insured if higher room chosen (room taken higher than eligible Room Category / Room Rent).

- `care_classic:wording:3.1.1~5` p9: "limited to 1% of the Sum Insured per day of Hospitalization."
- `care_classic:wording:3.1.1~5` p9: "ii. Single Private AC Room If the Policy"
- related clause (retrieved): `care_classic:wording:3.2.4` p13: "Notwithstanding anything to the contrary in the Policy, by choosing this Optional Benefit, the Company agrees to upgrade the eligibility of Room Rent / Room Category from '1% of SI per day' to 'Single Private AC Room', similarly ICU Charges limit from '2% of S"
- related clause (retrieved): `care_classic:wording:3.1.1~5` p9: "If the Insured Person is admitted in a Hospital room where the Room Category opted or Room Rent incurred is higher than the eligible Room Category/ Room Rent as specified in the Policy Schedule, then, I."
- related clause (retrieved): `care_classic:wording:2.2.24` p6: "Single Private AC Room means an air conditioned room in a Hospital where a single patient a l o n g w i t h the attendant is accommodated and which has an attached toilet (lavatory and bath)."

**m8. Co-payment** — _covered with conditions_

20% per Claim (first policy issued with entry age 61 years or above (eldest insured for floater)).

- `care_classic:wording:3~2` p7: "20% per Claim (over"
- related clause (retrieved): `care_classic:wording:Annexure III` p32: "Note: The below is a Non-exhaustive list of Network Hospitals under Smart Select optional cover. Please check the latest & complete list of Network Hospitals on https://www.careinsurance.com/smart-select-network-locator.html Fortis Hospital Ltd.-Wockhardt No 1"
- related clause (retrieved): `care_classic:wording:3.2.3` p13: "If this Optional Benefit is opted then, the mandatory co- payment of 20% which is applicable to Insured Person whose entry age is 61 Years or above shall be waived off."
- related clause (retrieved): `care_classic:wording:3.2.1` p12: "(i) If the Insured Person takes Medical Treatment in hospitals other than those listed in Annexure – III to the Policy Terms and Conditions, then the Policyholder/Insured Person shall bear a Co- Payment of 20% on each and every Claim arising in such regard, wh"

## 3. Costs

### Premium (1 year, tax-exclusive)

| variant | 1-year premium | 3-year premium | rate-chart cell |
|---|---|---|---|
| base | not stated: the document does not state which member's age prices a floater | not stated: the document does not state which member's age prices a floater | — |

If the eldest member's age is assumed (the document does not say which age prices a floater): 1-year Rs 11,269, 3-year Rs 31,835. This is an assumption, not a document fact.


### Out of pocket for illustrative hospital bills

**S1. Delivery (maternity) 900 days after the start, 3 nights in hospital.** Bill Rs 1,20,000 (3 nights; room Rs 15,000).

- Result: **Depends on your Policy Schedule:** maternity limit. Best case, if none of these limits applies: insurer pays Rs 1,20,000, you pay Rs 0.
  - initial waiting period (passed): policy age 900 days >= 30 days: passed — `care_classic:wording:4.Excl03` p17: "Expenses related to the treatment of any illness within 30 days from the first policy commencement date shall be excluded except claims arising due to an accident, provided the same are covered."
  - room rent (within limit): eligible room is a Single Private A/C Room (CIS summary); the room taken ('single private ac') is at or below it — `care_classic:cis:all~11` p9: "Single Private A/C Room (SI>=5Lac)" (from the CIS summary (wording prevails))
  - deductible (not applicable): no deductible (optional benefit; none supplied)
  - co-payment (not triggered): entry age 31 < 61 or waived: no age co-payment; no other co-payment percent is stated in the wording
  - sum insured cap (within limit): within the Rs 1,000,000 sum insured left — `care_classic:wording:3~1` p6: "shall not exceed the Sum Insured as mentioned in the policy schedule"
  - UNRESOLVED: maternity limit: 'up to amount specified in the Policy Schedule', amount not in the documents

**S2. Illness admission 200 days after the start, 4 nights, no pre-existing disease.** Bill Rs 1,50,000 (4 nights; room Rs 32,000).

- Result: insurer pays Rs 1,50,000, person pays Rs 0.
  - initial waiting period (passed): policy age 200 days >= 30 days: passed — `care_classic:wording:4.Excl03` p17: "Expenses related to the treatment of any illness within 30 days from the first policy commencement date shall be excluded except claims arising due to an accident, provided the same are covered."
  - room rent (within limit): eligible room is a Single Private A/C Room (CIS summary); the room taken ('single private ac') is at or below it — `care_classic:cis:all~11` p9: "Single Private A/C Room (SI>=5Lac)" (from the CIS summary (wording prevails))
  - deductible (not applicable): no deductible (optional benefit; none supplied)
  - co-payment (not triggered): entry age 31 < 61 or waived: no age co-payment; no other co-payment percent is stated in the wording
  - sum insured cap (within limit): within the Rs 1,000,000 sum insured left — `care_classic:wording:3~1` p6: "shall not exceed the Sum Insured as mentioned in the policy schedule"

- Order of calculation and assumptions: months are compared with days as 1 month = 30.4375 days; room-rent limit from the CIS summary (wording prevails): base plan; the optional Room Rent & ICU Modification benefit is not modelled; sum-insured cap uses the base sum insured passed in; restoration, bonus and top-up benefits are not modelled

### Watch-outs

- **Initial waiting:** 30 days (all; not applicable for accident claims or if Insured Person has Continuous Coverage for m) — `care_classic:wording:4.Excl03` p17
- **Pre-existing disease waiting:** 36 months (all (base policy)); 24 months (if the Optional Cover reducing the PED wait period is chosen) — `care_classic:wording:4.Excl01` p16
- **Specific-disease waiting:** 24 months (listed conditions, surgeries/treatments (list of specific diseases/procedures not in the p) — `care_classic:wording:4.Excl02~1` p16
- **Maternity waiting:** 24 month (Optional Benefit: Maternity and New Born Baby cover; starts from Policy Start Date or age ) — `care_classic:wording:3.2.14~1` p15
- **Exclusion codes extracted:** Excl02 (`4.Excl02~1`), Excl03 (`4.Excl03`), Excl11 (`4.Excl11`). This is the list found by the extraction, not a complete exclusion list; read section 'Exclusions' in the wording.
- **Sub-limits:** Total Knee Replacement (Optional Benefit with sub-limits and premium discount; amount per Policy Schedule); Hernia surgery (all types) (same Optional Benefit); Hysterectomy (same Optional Benefit); Surgeries for Benign Prostate Hypertrophy (BPH) (same Optional Benefit) (amounts for some items are only in the Policy Schedule)
- **Co-payment triggers:** 20% per Claim (first policy issued with entry age 61 years or above (eldest insured for floater)); 20% mandatory co-payment waived off if the Optional Benefit is opted (entry age 61 Years or above, with the waiver Optional Benefit); 20% on each and every Claim (treatment in hospitals not listed in Annexure III (discount Optional Benefit))

## 4. Side-by-side

See `reports/P2__comparison.md` for all four policies.

## 5. Limits of this report

- Only what the four public documents state is used; a value that lives in the Policy Schedule is shown as not stated.
- The extraction of parameters was gated for verbatim quotes, but a quote can be correct and its reading still wrong: check the cited page before relying on a line.
- No claim about the 'best' policy is made.
- Decision support on public policy documents. This is not insurance advice.

