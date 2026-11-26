# Care Classic (Care Health): fit report for P1: Ananya (28), single, no existing conditions, Bengaluru

_Decision support on public policy documents. This is not insurance advice._ Report date 2026-11-19.

## 1. Profile and assumptions

- Insured: ages 28, city Bengaluru, individual policy, sum insured Rs 10,00,000.
- Stated needs: Rs 10 lakh individual cover; lowest premium; no surprises at claim time (eval/personas.md).
- Premiums are the rate-chart base-plan premiums, tax-exclusive, 1 year unless a term is shown. GST on individual and floater health premiums is exempt from 22 Sept 2025 (project rules config), so none is added. Riders and optional benefits are not priced.
- Hospital bills in section 3 are **illustrative inputs** chosen for this project, not figures from any document. They assume the room taken is a Single Private A/C Room (the persona names no room); only Care's room rule uses this.
- Document version: UIN CHIHLIP26048V022526 (wording, CIS and rate chart for this policy must carry the same UIN; Aspire's CIS has a different UIN and is not used).

## 2. Needs checklist

**a1. Rs 10 lakh individual sum insured, priced in the rate chart (lowest premium: see the premium tables)** — _not available_

the Care rate chart has no individual (1A) grid, only family-floater types.

- `care_classic:cis:all~1` p1: "Sum Insured : 1L \ 2L \ 3L \ 4L \ 5L \ 7L \ 10L \ 15L \ 20L\25L" (from the CIS summary (wording prevails))
- related clause (retrieved): `care_classic:wording:3.2.7` p13: "Accidental Hospitalization In case any Claim is made for Emergency Care of any Injury due to an Accident during the Policy Period, the Company shall automatically provide an additional Sum Insured equal to the Sum Insured for In-patient Care for that Insured P"
- related clause (retrieved): `care_classic:wording:2.2.23` p6: "Sum Insured means the amount specified in the Policy Schedule, for which premium is paid by the Policyholder"
- related clause (retrieved): `care_classic:wording:3.1.3~3` p10: "If Insured wishes to opt for discount on premium instead of additional Sum Insured at the time of renewal, then the Insured would be eligible for a No Claim Discount of Rs."

**a2. Co-payment (no surprises at claim time)** — _covered with conditions_

20% per Claim (first policy issued with entry age 61 years or above (eldest insured for floater)).

- `care_classic:wording:3~2` p7: "20% per Claim (over"
- related clause (retrieved): `care_classic:wording:3.2.3` p13: "If this Optional Benefit is opted then, the mandatory co- payment of 20% which is applicable to Insured Person whose entry age is 61 Years or above shall be waived off."
- related clause (retrieved): `care_classic:wording:3.2.1` p12: "(i) If the Insured Person takes Medical Treatment in hospitals other than those listed in Annexure – III to the Policy Terms and Conditions, then the Policyholder/Insured Person shall bear a Co- Payment of 20% on each and every Claim arising in such regard, wh"
- related clause (retrieved): `care_classic:wording:Annexure III` p32: "Note: The below is a Non-exhaustive list of Network Hospitals under Smart Select optional cover. Please check the latest & complete list of Network Hospitals on https://www.careinsurance.com/smart-select-network-locator.html Fortis Hospital Ltd.-Wockhardt No 1"

**a3. Room-rent limit** — _covered with conditions_

1% of the Sum Insured per day of Hospitalization (when Policy Schedule states 'up to 1% of the Sum Insured per day'); Single Private AC Room (when Policy Schedule states 'Single Private AC Room' as eligible Room Category); ratable proportion of Associate Medical Expenses borne by insured if higher room chosen (room taken higher than eligible Room Category / Room Rent).

- `care_classic:wording:3.1.1~5` p9: "limited to 1% of the Sum Insured per day of Hospitalization."
- `care_classic:wording:3.1.1~5` p9: "ii. Single Private AC Room If the Policy"
- related clause (retrieved): `care_classic:wording:3.2.4` p13: "Notwithstanding anything to the contrary in the Policy, by choosing this Optional Benefit, the Company agrees to upgrade the eligibility of Room Rent / Room Category from '1% of SI per day' to 'Single Private AC Room', similarly ICU Charges limit from '2% of S"
- related clause (retrieved): `care_classic:wording:3.1.1~5` p9: "If the Insured Person is admitted in a Hospital room where the Room Category opted or Room Rent incurred is higher than the eligible Room Category/ Room Rent as specified in the Policy Schedule, then, I."
- related clause (retrieved): `care_classic:wording:2.2.24` p6: "Single Private AC Room means an air conditioned room in a Hospital where a single patient a l o n g w i t h the attendant is accommodated and which has an attached toilet (lavatory and bath)."

**a4. Sub-limits on specific treatments** — _not stated_

the value is in the Policy Schedule, which is not among the documents.

- `care_classic:wording:3.2.8` p14: "i. Treatment of Total Knee Replacement."
- `care_classic:wording:3.2.8` p14: "ii. Surgery for treatment of all types of Hernia"
- related clause (retrieved): `care_classic:wording:3.2.8` p14: "If this Optional Benefit is opted, then Policyholder is entitled for a discount on the Premium payable and there shall be sub-limits on listed treatments and procedures up to the amount specified against each treatment and procedures in the Policy Schedule and"
- related clause (retrieved): `care_classic:wording:3.1.5` p11: "If a Claim is payable under the Policy, then the Company agrees to automatically make the re-instatement of up to the base Sum Insured unlimited times in a policy year which is valid for that Policy Year only, subject to the conditions specified below:"
- related clause (retrieved): `care_classic:wording:3.2.12` p14: "& Advance Technology Methods Treatments Notwithstanding anything to the contrary in the Policy, by choosing this Optional Benefit the sub-limits on Cataract and Advance Technology Methods as mentioned in Clause 3.1.1 (viii) & (ix) shall be waived off."

**a5. Initial waiting period before claims start** — _covered with conditions_

30 days (all; not applicable for accident claims or if Insured Person has Continuous Coverage for m).

- `care_classic:wording:4.Excl03` p17: "Expenses related to the treatment of any illness within 30 days from the first policy commencement date shall be excluded except claims arising due to an accident, provided the same are covered."
- related clause (retrieved): `care_classic:wording:4.Excl02~1` p16: "(ii) Specific Waiting Period:"
- related clause (retrieved): `care_classic:wording:4.Excl03` p17: "(iii) 30-day waiting period- Code- Excl03 a."
- related clause (retrieved): `care_classic:wording:2.1.49` p5: "Specific waiting period means a period up to 36 months from the commencement of a health insurance policy during which period specified diseases/treatments (except due to an accident) are not covered."

**a6. Pre-existing disease waiting period** — _covered with conditions_

36 months (all (base policy)); 24 months (if the Optional Cover reducing the PED wait period is chosen).

- `care_classic:wording:4.Excl01` p16: "until the expiry of 36 months of continuous coverage after the date of inception of the first policy with insurer."
- `care_classic:wording:3.2.16` p16: "Choosing this Optional Cover reduces the applicable wait period of 36 months for Claims related to Pre- existing diseases, to 24 months."
- related clause (retrieved): `care_classic:wording:4.Excl02~1` p16: "(ii) Specific Waiting Period:"
- related clause (retrieved): `care_classic:wording:4.Excl01` p16: "(i) Pre-Existing Diseases:"
- related clause (retrieved): `care_classic:wording:2.1.37` p4: "Pre-existing Disease means any condition, ailment, injury or disease i."

**a7. Cashless intimation rule (notice before or after admission)** — _covered with conditions_

within 48 hours from the date of occurrence of event (notice of any illness, injury or contingency that may result in a claim); Claim must be filed within 30 days from the date of discharge (hospitalization) or actual date of loss (non-hospitalization) (all claims); at least 48 hours prior to planned date of admission (planned hospitalization).

- `care_classic:wording:6.1.4~1` p25: "notified with full particulars within 48 hours from"
- `care_classic:wording:6.1.4~1` p25: "Claim must be filed within 30 days from the date"
- related clause (retrieved): `care_classic:wording:6.1.2~1` p24: "(a) Cashless Facility The Company extends Cashless Facility as a mode to indemnify the medical expenses incurred by the Insured Person at a Network Provider."
- related clause (retrieved): `care_classic:wording:6.1.4~2` p26: "(v) In case of an Planned Hospitalization, the Company shall be notified either at the Company's call center or in writing at least 48 hours prior to planned date of admission to Hospital"
- related clause (retrieved): `care_classic:wording:5.2.3` p23: "Any knowledge or information of any circumstance or condition in relation to the Policyholder or Insured Person which is in possession of the Company other than that information expressly disclosed in the Proposal Form or otherwise in writing to the Company, s"

## 3. Costs

### Premium (1 year, tax-exclusive)

| variant | 1-year premium | 3-year premium | rate-chart cell |
|---|---|---|---|
| base | not available: the Care rate chart has no individual (1A) grid, only family-floater types | not available: the Care rate chart has no individual (1A) grid, only family-floater types | — |


### Out of pocket for illustrative hospital bills

**S1. Illness admission 200 days after the start, 4 nights in a single private A/C room, no pre-existing disease.** Bill Rs 1,50,000 (4 nights; room Rs 32,000).

- Result: insurer pays Rs 1,50,000, person pays Rs 0.
  - initial waiting period (passed): policy age 200 days >= 30 days: passed — `care_classic:wording:4.Excl03` p17: "Expenses related to the treatment of any illness within 30 days from the first policy commencement date shall be excluded except claims arising due to an accident, provided the same are covered."
  - room rent (within limit): eligible room is a Single Private A/C Room (CIS summary); the room taken ('single private ac') is at or below it — `care_classic:cis:all~11` p9: "Single Private A/C Room (SI>=5Lac)" (from the CIS summary (wording prevails))
  - deductible (not applicable): no deductible (optional benefit; none supplied)
  - co-payment (not triggered): entry age 28 < 61 or waived: no age co-payment; no other co-payment percent is stated in the wording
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

See `reports/P1__comparison.md` for all four policies.

## 5. Limits of this report

- Only what the four public documents state is used; a value that lives in the Policy Schedule is shown as not stated.
- The extraction of parameters was gated for verbatim quotes, but a quote can be correct and its reading still wrong: check the cited page before relying on a line.
- No claim about the 'best' policy is made.
- Decision support on public policy documents. This is not insurance advice.

