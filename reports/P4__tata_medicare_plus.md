# Tata AIG Medicare Plus: fit report for P4: Mr Sharma (62) and Mrs Sharma (60), Mr Sharma has type 2 diabetes, Delhi

_Decision support on public policy documents. This is not insurance advice._ Report date 2026-11-19.

## 1. Profile and assumptions

- Insured: ages 62, 60, city Delhi, family floater, sum insured Rs 10,00,000.
- Stated needs: Rs 10 lakh cover; how long before diabetes-related care is covered; any co-pay (eval/personas.md).
- Premiums are the rate-chart base-plan premiums, tax-exclusive, 1 year unless a term is shown. GST on individual and floater health premiums is exempt from 22 Sept 2025 (project rules config), so none is added. Riders and optional benefits are not priced.
- Hospital bills in section 3 are **illustrative inputs** chosen for this project, not figures from any document. They assume the room taken is a Single Private A/C Room (the persona names no room); only Care's room rule uses this.
- Document version: UIN TATHLIP21253V022021 (wording, CIS and rate chart for this policy must carry the same UIN; Aspire's CIS has a different UIN and is not used).

## 2. Needs checklist

**d1. Diabetes-related claims: pre-existing disease waiting period** — _covered with conditions_

36 months (all; reduced to the extent of prior continuous coverage under portability); diabetes is mentioned in the clauses listed below (a mention is not necessarily a waiting-period rule: read the context).

- `tata_medicare_plus:wording:3.Excl01` p9: "until the expiry of 36 months of continuous coverage after the date of inception of the first policy with us."
- `tata_medicare_plus:wording:3.Excl06` p11: "Uncontrolled Type2 Diabetes"
- `tata_medicare_plus:wording:3.ii.2` p13: "Any treatment and associated expenses for alopecia, baldness, wigs, or toupees, medical supplies including elastic stockings, diabetic test strips, and similar products."
- related clause (retrieved): `tata_medicare_plus:wording:3.Excl01` p9: "Pre-existing Diseases Waiting Period (Code- Excl01):"
- related clause (retrieved): `tata_medicare_plus:wording:3.Excl02~1` p10: "If any of the specified disease/ procedure falls under the waiting period specified for pre-Existing diseases, then the longer of the two waiting periods shall apply."
- related clause (retrieved): `tata_medicare_plus:wording:1.i.30` p6: "“Pre-existing disease (PED)” means any condition, ailment, injury or disease:"

**d2. Diabetes complications under a specific-disease waiting period** — _covered with conditions_

24 months (listed conditions, surgeries/treatments (Excl02), not applicable to accident claims); two years (listed treatments (adenoidectomy, tonsillectomy, hysterectomy, joint replacement, cholecys).

- `tata_medicare_plus:wording:3.Excl02~1` p10: "until the expiry of 24 months of continuous coverage after the date of inception of the first policy with us."
- `tata_medicare_plus:wording:3.Excl02~2` p10: "The following treatments are covered after a waiting period of two years irrespective of the illness for which it is done:"
- related clause (retrieved): `tata_medicare_plus:wording:3.Excl02~1` p10: "Specified Disease/Procedure Waiting Period (Code- Excl02):"
- related clause (retrieved): `tata_medicare_plus:wording:3.Excl01` p9: "Pre-existing Diseases Waiting Period (Code- Excl01):"
- related clause (retrieved): `tata_medicare_plus:wording:1.i.30` p6: "“Pre-existing disease (PED)” means any condition, ailment, injury or disease: a) that is/are diagnosed by a physician not more than 36 months prior to the date of commencement of the policy issued by the insurer; or b) for which medical advice or treatment was"

**d3. Co-payment for senior entry ages** — _not stated_

the documents do not state it.

- related clause (retrieved): `tata_medicare_plus:wording:4.16` p18: "i. Premium to be paid for the Policy Period before Policy Commencement date as opted by You in the proposal form. ii. Long term premium discount of 5% and 10% is applicable for pol icy with tenure of 2 and 3 years respectively."
- related clause (retrieved): `tata_medicare_plus:wording:4.3` p14: "i. /The Company shall settle or reject a claim, as the case may be, within 15 days from the date of receipt of last necessary document. ii. Inthe case of delay in the payment of a claim, the Company shall be liable to pay interest to the policyholder from the"
- related clause (retrieved): `tata_medicare_plus:wording:3.Excl06` p11: "iii. Obesity/ Weight Control (Code- Excl06): Expenses related to surgical treatment of obesity that does not fulfil the below conditions: a. Surgery to be conducted is upon the advice of the Doctor; b. The surgery/Procedu re conducted should be supported by cl"

**d4. Rs 10 lakh sum insured on a floater for two seniors** — _covered with conditions_

Rs 10,00,000 is priced in the rate chart for this profile (cell on page 1); the chart has per-person rates and a floater discount for 2 members (page 1).

- rate chart, page 1
- related clause (retrieved): `tata_medicare_plus:wording:2.B9` p8: "We will cover for expenses for a Preventive Health Check-up upto 1% of previous sum insured subject to a maximum of Rs."
- related clause (retrieved): `tata_medicare_plus:wording:4.20` p18: "Sum Insured and/or Deductible can be changed only at the time of renewal subject to underwr ting i guidelines of the company."
- related clause (retrieved): `tata_medicare_plus:wording:Preamble` p2: "Each Benefit is subject to its Sum Insured and deductible as specified in the Policy Schedule, but Our liability in aggregate to make payment in respect of any and all Benefits shall belimited to the Sum Insured and will only begin when the deductible is excee"

**d5. Room-rent limit** — _not stated_

the wording defines Room Rent but states no room-rent limit and no proportionate deduction.

- related clause (retrieved): `tata_medicare_plus:wording:1.i.37` p6: "Room Rent means the amount charged by a Hospital towards Room and Boarding expenses and shall include the associated medical expenses."
- related clause (retrieved): `tata_medicare_plus:wording:1.i.14` p4: "the patient takes treatment at home on account of non-availability of room in a hospital."
- related clause (retrieved): `tata_medicare_plus:wording:3.ii.2` p13: "i. War or any act of war, invasion, act of foreign enemy, civil war, public defence, rebellion, revolution, insurrection, military or usurped acts, nuclear weapons/materials, chemical and biological weapons, ionising radiation. ii Any Insured Person's particip"

**d6. Initial waiting period before claims start** — _covered with conditions_

30 days (all illnesses except accident claims; not applicable if Insured Person has Continuous Cove).

- `tata_medicare_plus:wording:3.Excl03` p11: "Expenses related to the treatment of any illness within 30 days from the first policy commencement date shall be excluded except claims arising due to an accident, provided the same are covered."
- related clause (retrieved): `tata_medicare_plus:wording:3.Excl02~1` p10: "Specified Disease/Procedure Waiting Period (Code- Excl02):"
- related clause (retrieved): `tata_medicare_plus:wording:3.Excl01` p9: "Pre-existing Diseases Waiting Period (Code- Excl01):"
- related clause (retrieved): `tata_medicare_plus:wording:3.Excl03` p11: "©30DaysWaiting Period (Code- Excl03):"

**d7. Renewal available at older ages** — _covered_

Policy shall ordinarily be renewable except on grounds of established fraud, non-disclosure or misrepresentation.

- `tata_medicare_plus:wording:4.9~1` p16: "The policy shall ordinarily be renewable except on grounds of established fraud, non-disclosure or misrepresentation."
- related clause (retrieved): `tata_medicare_plus:wording:1.i.36` p6: "Renewal means the terms on which the contract of insurance can be renewed on mutual consent with a provision of grace period for treating the renewal continuous for the purpose of gaining credit for pre- existing diseases, time-bound exclusions and for all wai"
- related clause (retrieved): `tata_medicare_plus:wording:4.21` p19: "The change of Policyholder is permitted only at the time of renewal."
- related clause (retrieved): `tata_medicare_plus:wording:4.9~1` p16: "The insured person will have the option to port the policy to other insurers by applying to such insurer to port the entire policy along with all the members of the family, if any, at least 30 days before, but not earlier than 60 days from the policy renewal d"

**d8. Pre- and post-hospitalisation cover** — _covered with conditions_

90 days (post-hospitalisation, benefit B3 (payable if a claim is admitted under B1, B4 or B6)); 60 days (AYUSH benefit B7 pre-hospitalisation); 90 days (AYUSH benefit B7 post-hospitalisation).

- `tata_medicare_plus:wording:2.B3` p7: "90 days after discharge from the hospital."
- `tata_medicare_plus:wording:2.B7` p8: "period of upto 60 days before the date of"
- related clause (retrieved): `tata_medicare_plus:wording:2.B2` p7: "We will cover for expenses for Pre- Hospitalization consultations, investigations and medicines incurred upto 60 days before the date of admission to the hospital. The benefit is payable if We have admitted a claim under B1 or B4 or B6."
- related clause (retrieved): `tata_medicare_plus:wording:2.B3` p7: "We will cover for expenses for Post- Hospitalization consultations, investigations and medicines incurred upto 90 days after discharge from the hospital. The benefit is payable if We have admitted a claim under B1 or B4 or B6."
- related clause (retrieved): `tata_medicare_plus:wording:5.4~2` p21: "In case of pre/post hospitalization claim Prescriptions must be submitted with the corresponding Doctor/ hospital invoice."

## 3. Costs

### Premium (1 year, tax-exclusive)

| variant | 1-year premium | 3-year premium | rate-chart cell |
|---|---|---|---|
| deductible_2L | Rs 27,771 | Rs 88,455 | p1 |
| deductible_3L | Rs 21,800 | Rs 68,560 | p2 |
| deductible_5L | Rs 8,506 | Rs 24,676 | p2 |
| deductible_10L | Rs 7,238 | Rs 20,223 | p2 |
| deductible_15L | Rs 6,875 | Rs 19,211 | p3 |
| deductible_20L | Rs 6,532 | Rs 18,251 | p3 |

- Tata is priced by deductible variant: the insurer pays only above the deductible. Premium is not comparable one-to-one with the other policies.
- Floater = sum of per-person premiums then floater discount, as in the rate chart's illustrations A to C

### Out of pocket for illustrative hospital bills

**S1. Diabetes-related admission 12 months after the start, 4 nights (pre-existing disease).** Bill Rs 2,00,000 (4 nights; room Rs 24,000).

- Result: the claim is **not payable**: insurer pays Rs 0, person pays Rs 2,00,000.
  - initial waiting period (passed): policy age 365 days >= 30 days: passed — `tata_medicare_plus:wording:3.Excl03` p11: "Expenses related to the treatment of any illness within 30 days from the first policy commencement date shall be excluded except claims arising due to an accident, provided the same are covered."
  - pre-existing waiting period (excluded): 12 months of cover, 36 required — `tata_medicare_plus:wording:3.Excl01` p9: "until the expiry of 36 months of continuous coverage after the date of inception of the first policy with us."

**S2. The same admission 40 months after the start.** Bill Rs 2,00,000 (4 nights; room Rs 24,000).

- Result: **Depends on your Policy Schedule:** room-rent limit / proportionate deduction; co-payment. Best case, if none of these limits applies: insurer pays Rs 0, you pay Rs 2,00,000.
  - initial waiting period (passed): policy age 1218 days >= 30 days: passed — `tata_medicare_plus:wording:3.Excl03` p11: "Expenses related to the treatment of any illness within 30 days from the first policy commencement date shall be excluded except claims arising due to an accident, provided the same are covered."
  - pre-existing waiting period (passed): 40 months >= 36: passed — `tata_medicare_plus:wording:3.Excl01` p9: "until the expiry of 36 months of continuous coverage after the date of inception of the first policy with us."
  - room rent (unresolved): the wording defines Room Rent but states no room-rent limit and no proportionate deduction — `tata_medicare_plus:wording:1.i.37` p6: "Room Rent means the amount charged by a Hospital towards Room and Boarding expenses"
  - deductible (applied): deductible Rs 200,000, Rs 0 already used this year: Rs 200,000 stays with the person — `tata_medicare_plus:wording:Preamble` p2: "will only begin when the deductible is exceeded"
  - co-payment (unresolved): no percent stated in the wording
  - sum insured cap (within limit): within the Rs 1,000,000 sum insured left — `tata_medicare_plus:wording:Preamble` p2: "Our liability in aggregate to make payment in respect of any and all Benefits shall belimited to the Sum Insured"
  - UNRESOLVED: room-rent limit / proportionate deduction: the wording defines Room Rent but states no room-rent limit and no proportionate deduction
  - UNRESOLVED: co-payment: the wording states no co-payment percent; a Policy Schedule may show one

**S3. Other illness 6 months after the start, 3 nights (not pre-existing).** Bill Rs 1,00,000 (3 nights; room Rs 30,000).

- Result: **Depends on your Policy Schedule:** room-rent limit / proportionate deduction; co-payment. Best case, if none of these limits applies: insurer pays Rs 0, you pay Rs 1,00,000.
  - initial waiting period (passed): policy age 183 days >= 30 days: passed — `tata_medicare_plus:wording:3.Excl03` p11: "Expenses related to the treatment of any illness within 30 days from the first policy commencement date shall be excluded except claims arising due to an accident, provided the same are covered."
  - room rent (unresolved): the wording defines Room Rent but states no room-rent limit and no proportionate deduction — `tata_medicare_plus:wording:1.i.37` p6: "Room Rent means the amount charged by a Hospital towards Room and Boarding expenses"
  - deductible (applied): deductible Rs 200,000, Rs 0 already used this year: Rs 100,000 stays with the person — `tata_medicare_plus:wording:Preamble` p2: "will only begin when the deductible is exceeded"
  - co-payment (unresolved): no percent stated in the wording
  - sum insured cap (within limit): within the Rs 1,000,000 sum insured left — `tata_medicare_plus:wording:Preamble` p2: "Our liability in aggregate to make payment in respect of any and all Benefits shall belimited to the Sum Insured"
  - UNRESOLVED: room-rent limit / proportionate deduction: the wording defines Room Rent but states no room-rent limit and no proportionate deduction
  - UNRESOLVED: co-payment: the wording states no co-payment percent; a Policy Schedule may show one

- Order of calculation and assumptions: months are compared with days as 1 month = 30.4375 days

### Watch-outs

- **Initial waiting:** 30 days (all illnesses except accident claims; not applicable if Insured Person has Continuous Cove) — `tata_medicare_plus:wording:3.Excl03` p11
- **Pre-existing disease waiting:** 36 months (all; reduced to the extent of prior continuous coverage under portability) — `tata_medicare_plus:wording:3.Excl01` p9
- **Specific-disease waiting:** 24 months (listed conditions, surgeries/treatments (Excl02), not applicable to accident claims); two years (listed treatments (adenoidectomy, tonsillectomy, hysterectomy, joint replacement, cholecys) — `tata_medicare_plus:wording:3.Excl02~1` p10
- **Maternity waiting:** not stated in the documents
- **Exclusion codes extracted:** Excl01 (`3.Excl01`), Excl02 (`3.Excl02~1`), Excl03 (`3.Excl03`), Excl11 (`3.Excl11`). This is the list found by the extraction, not a complete exclusion list; read section 'Exclusions' in the wording.
- **Sub-limits:** Preventive Health Check-up: 1% of previous sum insured, maximum Rs. 10,000/- per policy (payable once after every block of two continuous claim free policy years)
- **Co-payment triggers:** no co-payment percent is stated in the wording (the Policy Schedule may show one)

## 4. Side-by-side

See `reports/P4__comparison.md` for all four policies.

## 5. Limits of this report

- Only what the four public documents state is used; a value that lives in the Policy Schedule is shown as not stated.
- The extraction of parameters was gated for verbatim quotes, but a quote can be correct and its reading still wrong: check the cited page before relying on a line.
- No claim about the 'best' policy is made.
- Decision support on public policy documents. This is not insurance advice.

