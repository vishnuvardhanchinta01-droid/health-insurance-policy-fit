# Tata AIG Medicare Plus: fit report for P2: Rahul (31) and Meera (29), planning a child in about 2 years, Hyderabad

_Decision support on public policy documents. This is not insurance advice._ Report date 2026-11-19.

## 1. Profile and assumptions

- Insured: ages 31, 29, city Hyderabad, family floater, sum insured Rs 10,00,000.
- Stated needs: Maternity cover; Rs 10 lakh floater (eval/personas.md).
- Premiums are the rate-chart base-plan premiums, tax-exclusive, 1 year unless a term is shown. GST on individual and floater health premiums is exempt from 22 Sept 2025 (project rules config), so none is added. Riders and optional benefits are not priced.
- Hospital bills in section 3 are **illustrative inputs** chosen for this project, not figures from any document. They assume the room taken is a Single Private A/C Room (the persona names no room); only Care's room rule uses this.
- Document version: UIN TATHLIP21253V022021 (wording, CIS and rate chart for this policy must carry the same UIN; Aspire's CIS has a different UIN and is not used).

## 2. Needs checklist

**m1. Maternity cover (delivery expenses)** — _excluded_

childbirth and related expenses are an exclusion (Code Excl18).

- `tata_medicare_plus:wording:3.Excl18` p12: "Medical treatment expenses traceable to childbirth (including complicated deliveries and caesarean sections"
- related clause (retrieved): `tata_medicare_plus:wording:3.Excl18` p12: "Maternity (Code- Excl18):"
- related clause (retrieved): `tata_medicare_plus:wording:2.B1` p7: "Wewill cover for expenses for hospitalization due to disease/illness/Injury during the policy period that requires an Insured Person's admission in a hospital as an inpatient. Medical expenses directly related to the hospitalization would be payable."
- related clause (retrieved): `tata_medicare_plus:wording:2.B2` p7: "We will cover for expenses for Pre- Hospitalization consultations, investigations and medicines incurred upto 60 days before the date of admission to the hospital. The benefit is payable if We have admitted a claim under B1 or B4 or B6."

**m2. Maternity waiting period short enough for a child in about 2 years** — _excluded_

childbirth and related expenses are an exclusion (Code Excl18).

- `tata_medicare_plus:wording:3.Excl18` p12: "Medical treatment expenses traceable to childbirth (including complicated deliveries and caesarean sections"
- related clause (retrieved): `tata_medicare_plus:wording:3.Excl02~1` p10: "Specified Disease/Procedure Waiting Period (Code- Excl02):"
- related clause (retrieved): `tata_medicare_plus:wording:3.Excl01` p9: "Pre-existing Diseases Waiting Period (Code- Excl01):"
- related clause (retrieved): `tata_medicare_plus:wording:3.Excl03` p11: "©30DaysWaiting Period (Code- Excl03):"

**m3. Stated amount limit for maternity** — _not stated_

Policy has no maternity benefit: childbirth expenses are excluded under Excl18..

- related clause (retrieved): `tata_medicare_plus:wording:3.Excl18` p12: "Maternity (Code- Excl18):"
- related clause (retrieved): `tata_medicare_plus:wording:2.B9` p8: "The limit is the maximum per policy and more than one insured can utilize the amount."
- related clause (retrieved): `tata_medicare_plus:wording:3.ii.2` p13: "Any claim within the deductible limit as specified in the policy schedule."

**m4. Rs 10 lakh sum insured on a family floater** — _covered with conditions_

Rs 10,00,000 is priced in the rate chart for this profile (cell on page 1); the chart has per-person rates and a floater discount for 2 members (page 1).

- rate chart, page 1
- related clause (retrieved): `tata_medicare_plus:wording:4.20` p18: "Sum Insured and/or Deductible can be changed only at the time of renewal subject to underwr ting i guidelines of the company."
- related clause (retrieved): `tata_medicare_plus:wording:Preamble` p2: "Each Benefit is subject to its Sum Insured and deductible as specified in the Policy Schedule, but Our liability in aggregate to make payment in respect of any and all Benefits shall belimited to the Sum Insured and will only begin when the deductible is excee"
- related clause (retrieved): `tata_medicare_plus:wording:2.B9` p8: "We will cover for expenses for a Preventive Health Check-up upto 1% of previous sum insured subject to a maximum of Rs."

**m5. Initial waiting period before claims start** — _covered with conditions_

30 days (all illnesses except accident claims; not applicable if Insured Person has Continuous Cove).

- `tata_medicare_plus:wording:3.Excl03` p11: "Expenses related to the treatment of any illness within 30 days from the first policy commencement date shall be excluded except claims arising due to an accident, provided the same are covered."
- related clause (retrieved): `tata_medicare_plus:wording:3.Excl02~1` p10: "Specified Disease/Procedure Waiting Period (Code- Excl02):"
- related clause (retrieved): `tata_medicare_plus:wording:3.Excl01` p9: "Pre-existing Diseases Waiting Period (Code- Excl01):"
- related clause (retrieved): `tata_medicare_plus:wording:3.Excl03` p11: "©30DaysWaiting Period (Code- Excl03):"

**m6. Pre-existing disease waiting period** — _covered with conditions_

36 months (all; reduced to the extent of prior continuous coverage under portability).

- `tata_medicare_plus:wording:3.Excl01` p9: "until the expiry of 36 months of continuous coverage after the date of inception of the first policy with us."
- related clause (retrieved): `tata_medicare_plus:wording:3.Excl02~1` p10: "Specified Disease/Procedure Waiting Period (Code- Excl02):"
- related clause (retrieved): `tata_medicare_plus:wording:3.Excl01` p9: "Pre-existing Diseases Waiting Period (Code- Excl01):"
- related clause (retrieved): `tata_medicare_plus:wording:1.i.30` p6: "“Pre-existing disease (PED)” means any condition, ailment, injury or disease:"

**m7. Room-rent limit** — _not stated_

the wording defines Room Rent but states no room-rent limit and no proportionate deduction.

- related clause (retrieved): `tata_medicare_plus:wording:1.i.37` p6: "Room Rent means the amount charged by a Hospital towards Room and Boarding expenses and shall include the associated medical expenses."
- related clause (retrieved): `tata_medicare_plus:wording:1.i.14` p4: "the patient takes treatment at home on account of non-availability of room in a hospital."
- related clause (retrieved): `tata_medicare_plus:wording:3.ii.2` p13: "i. War or any act of war, invasion, act of foreign enemy, civil war, public defence, rebellion, revolution, insurrection, military or usurped acts, nuclear weapons/materials, chemical and biological weapons, ionising radiation. ii Any Insured Person's particip"

**m8. Co-payment** — _not stated_

the documents do not state it.

- related clause (retrieved): `tata_medicare_plus:wording:4.3` p14: "i. /The Company shall settle or reject a claim, as the case may be, within 15 days from the date of receipt of last necessary document. ii. Inthe case of delay in the payment of a claim, the Company shall be liable to pay interest to the policyholder from the"
- related clause (retrieved): `tata_medicare_plus:wording:5.2` p19: "Treatment,/Treat me nt ,/Cashless Service is /We must be given Consultation or/Consultation or} Available: notice that the Insured Procedure: Procedure Taken at: Person wishes to take advantage of the cashless service accompanied by full particulars: If any pl"
- related clause (retrieved): `tata_medicare_plus:wording:4.4` p14: "Any payment to the policyholder, insured person or his/ her nominees or his/ her legal representative or assignee or to the Hospital, as the case may be, for any benefit under the policy shall be a valid discharge towards payment of claim by the Company to the"

## 3. Costs

### Premium (1 year, tax-exclusive)

| variant | 1-year premium | 3-year premium | rate-chart cell |
|---|---|---|---|
| deductible_2L | Rs 7,862 | Rs 21,228 | p1 |
| deductible_3L | Rs 5,333 | Rs 14,399 | p2 |
| deductible_5L | Rs 2,875 | Rs 7,763 | p2 |
| deductible_10L | Rs 2,136 | Rs 5,767 | p2 |
| deductible_15L | Rs 2,029 | Rs 5,478 | p3 |
| deductible_20L | Rs 1,928 | Rs 5,206 | p3 |

- Tata is priced by deductible variant: the insurer pays only above the deductible. Premium is not comparable one-to-one with the other policies.
- Floater = sum of per-person premiums then floater discount, as in the rate chart's illustrations A to C

### Out of pocket for illustrative hospital bills

**S1. Delivery (maternity) 900 days after the start, 3 nights in hospital.** Bill Rs 1,20,000 (3 nights; room Rs 15,000).

- Result: the claim is **not payable**: insurer pays Rs 0, person pays Rs 1,20,000.
  - maternity (excluded): childbirth expenses are an exclusion in this policy (Excl18) — `tata_medicare_plus:wording:3.Excl18` p12: "Medical treatment expenses traceable to childbirth (including complicated deliveries and caesarean sections"

**S2. Illness admission 200 days after the start, 4 nights, no pre-existing disease.** Bill Rs 1,50,000 (4 nights; room Rs 32,000).

- Result: **Depends on your Policy Schedule:** room-rent limit / proportionate deduction; co-payment. Best case, if none of these limits applies: insurer pays Rs 0, you pay Rs 1,50,000.
  - initial waiting period (passed): policy age 200 days >= 30 days: passed — `tata_medicare_plus:wording:3.Excl03` p11: "Expenses related to the treatment of any illness within 30 days from the first policy commencement date shall be excluded except claims arising due to an accident, provided the same are covered."
  - room rent (unresolved): the wording defines Room Rent but states no room-rent limit and no proportionate deduction — `tata_medicare_plus:wording:1.i.37` p6: "Room Rent means the amount charged by a Hospital towards Room and Boarding expenses"
  - deductible (applied): deductible Rs 200,000, Rs 0 already used this year: Rs 150,000 stays with the person — `tata_medicare_plus:wording:Preamble` p2: "will only begin when the deductible is exceeded"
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

See `reports/P2__comparison.md` for all four policies.

## 5. Limits of this report

- Only what the four public documents state is used; a value that lives in the Policy Schedule is shown as not stated.
- The extraction of parameters was gated for verbatim quotes, but a quote can be correct and its reading still wrong: check the cited page before relying on a line.
- No claim about the 'best' policy is made.
- Decision support on public policy documents. This is not insurance advice.

