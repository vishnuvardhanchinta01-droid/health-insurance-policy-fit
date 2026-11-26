# Tata AIG Medicare Plus: fit report for P1: Ananya (28), single, no existing conditions, Bengaluru

_Decision support on public policy documents. This is not insurance advice._ Report date 2026-11-19.

## 1. Profile and assumptions

- Insured: ages 28, city Bengaluru, individual policy, sum insured Rs 10,00,000.
- Stated needs: Rs 10 lakh individual cover; lowest premium; no surprises at claim time (eval/personas.md).
- Premiums are the rate-chart base-plan premiums, tax-exclusive, 1 year unless a term is shown. GST on individual and floater health premiums is exempt from 22 Sept 2025 (project rules config), so none is added. Riders and optional benefits are not priced.
- Hospital bills in section 3 are **illustrative inputs** chosen for this project, not figures from any document. They assume the room taken is a Single Private A/C Room (the persona names no room); only Care's room rule uses this.
- Document version: UIN TATHLIP21253V022021 (wording, CIS and rate chart for this policy must carry the same UIN; Aspire's CIS has a different UIN and is not used).

## 2. Needs checklist

**a1. Rs 10 lakh individual sum insured, priced in the rate chart (lowest premium: see the premium tables)** — _covered with conditions_

Rs 10,00,000 is priced in the rate chart for this profile (cell on page 1).

- rate chart, page 1
- related clause (retrieved): `tata_medicare_plus:wording:4.20` p18: "Sum Insured and/or Deductible can be changed only at the time of renewal subject to underwr ting i guidelines of the company."
- related clause (retrieved): `tata_medicare_plus:wording:2.B9` p8: "We will cover for expenses for a Preventive Health Check-up upto 1% of previous sum insured subject to a maximum of Rs."
- related clause (retrieved): `tata_medicare_plus:wording:1.i.9` p3: "Cumulative Bonus means any increase or addition in the Sum Insured granted by the insurer without an associated increase in premium."

**a2. Co-payment (no surprises at claim time)** — _not stated_

the documents do not state it.

- related clause (retrieved): `tata_medicare_plus:wording:4.3` p14: "i. /The Company shall settle or reject a claim, as the case may be, within 15 days from the date of receipt of last necessary document. ii. Inthe case of delay in the payment of a claim, the Company shall be liable to pay interest to the policyholder from the"
- related clause (retrieved): `tata_medicare_plus:wording:5` p19: "This section explains about the procedures involved to file a valid claim by the insured member and processes related in managing the claim by TPA or Us. All the procedures and processes such as notification of claim, availing cashless service, supporting clai"
- related clause (retrieved): `tata_medicare_plus:wording:2.B14` p9: "i. 50% cumulative bonus will be applied on the Sum Insured for next policy year under the Policy after every claim free Policy Year, provided that the Policy is renewed with Us and without a break. The maximum cumulative bonus shall not exceed 100% of the Sum"

**a3. Room-rent limit** — _not stated_

the wording defines Room Rent but states no room-rent limit and no proportionate deduction.

- related clause (retrieved): `tata_medicare_plus:wording:1.i.37` p6: "Room Rent means the amount charged by a Hospital towards Room and Boarding expenses and shall include the associated medical expenses."
- related clause (retrieved): `tata_medicare_plus:wording:1.i.14` p4: "the patient takes treatment at home on account of non-availability of room in a hospital."
- related clause (retrieved): `tata_medicare_plus:wording:3.ii.2` p13: "i. War or any act of war, invasion, act of foreign enemy, civil war, public defence, rebellion, revolution, insurrection, military or usurped acts, nuclear weapons/materials, chemical and biological weapons, ionising radiation. ii Any Insured Person's particip"

**a4. Sub-limits on specific treatments** — _covered with conditions_

Preventive Health Check-up: 1% of previous sum insured, maximum Rs. 10,000/- per policy (payable once after every block of two continuous claim free policy years).

- `tata_medicare_plus:wording:2.B9` p8: "upto 1% of previous sum insured subject to a maximum of Rs. 10,000/- per policy"
- related clause (retrieved): `tata_medicare_plus:wording:3.Excl16` p12: "x. Unproven treatments (Code- Excl16): Expenses related to any unproven treatment, services and supplies for or in connection with any treatment. Unproven treatments are treatments, procedures or supplies that lack significant medical documentation to support"
- related clause (retrieved): `tata_medicare_plus:wording:3.ii` p13: "than as mentioned under Section 3 (i) above)"
- related clause (retrieved): `tata_medicare_plus:wording:1.ii` p6: "as mentioned under Section 1 (i) above)"

**a5. Initial waiting period before claims start** — _covered with conditions_

30 days (all illnesses except accident claims; not applicable if Insured Person has Continuous Cove).

- `tata_medicare_plus:wording:3.Excl03` p11: "Expenses related to the treatment of any illness within 30 days from the first policy commencement date shall be excluded except claims arising due to an accident, provided the same are covered."
- related clause (retrieved): `tata_medicare_plus:wording:3.Excl02~1` p10: "Specified Disease/Procedure Waiting Period (Code- Excl02):"
- related clause (retrieved): `tata_medicare_plus:wording:3.Excl01` p9: "Pre-existing Diseases Waiting Period (Code- Excl01):"
- related clause (retrieved): `tata_medicare_plus:wording:3.Excl03` p11: "©30DaysWaiting Period (Code- Excl03):"

**a6. Pre-existing disease waiting period** — _covered with conditions_

36 months (all; reduced to the extent of prior continuous coverage under portability).

- `tata_medicare_plus:wording:3.Excl01` p9: "until the expiry of 36 months of continuous coverage after the date of inception of the first policy with us."
- related clause (retrieved): `tata_medicare_plus:wording:3.Excl02~1` p10: "Specified Disease/Procedure Waiting Period (Code- Excl02):"
- related clause (retrieved): `tata_medicare_plus:wording:3.Excl01` p9: "Pre-existing Diseases Waiting Period (Code- Excl01):"
- related clause (retrieved): `tata_medicare_plus:wording:1.i.30` p6: "“Pre-existing disease (PED)” means any condition, ailment, injury or disease:"

**a7. Cashless intimation rule (notice before or after admission)** — _covered with conditions_

At least 48 hours prior to the Insured Person's admission (planned hospitalisation); Within 24 hours of the Insured Person's admission to Hospital (emergency hospitalisation); Documents required within 15 days or earlier of Our request or the Insured Person's discharge from Hospitalization or completion of treatment (document submission).

- `tata_medicare_plus:wording:5.1` p19: "At least 48 hours prior to the Insured Person's"
- `tata_medicare_plus:wording:5.1` p19: "Within 24 hours of the Insured Person's"
- related clause (retrieved): `tata_medicare_plus:wording:5.3~1` p20: "/ Cashless Service is only available at Network Hospitals."
- related clause (retrieved): `tata_medicare_plus:wording:5.2` p19: "Treatment,/Treat me nt ,/Cashless Service is /We must be given Consultation or/Consultation or} Available:"
- related clause (retrieved): `tata_medicare_plus:wording:1.i.6` p3: "Cashless facility means a facility extended by the insurer to the insured where the payments, of the costs of treatment undergone by the insured in accordance with the policy terms and conditions, are directly made to the network provider by the insurer to the"

## 3. Costs

### Premium (1 year, tax-exclusive)

| variant | 1-year premium | 3-year premium | rate-chart cell |
|---|---|---|---|
| deductible_2L | Rs 4,914 | Rs 13,268 | p1 |
| deductible_3L | Rs 3,333 | Rs 8,999 | p2 |
| deductible_5L | Rs 1,797 | Rs 4,852 | p2 |
| deductible_10L | Rs 1,335 | Rs 3,605 | p2 |
| deductible_15L | Rs 1,268 | Rs 3,424 | p3 |
| deductible_20L | Rs 1,205 | Rs 3,254 | p3 |

- Tata is priced by deductible variant: the insurer pays only above the deductible. Premium is not comparable one-to-one with the other policies.
- bought as individual policies: per-person premiums added, no floater discount

### Out of pocket for illustrative hospital bills

**S1. Illness admission 200 days after the start, 4 nights in a single private A/C room, no pre-existing disease.** Bill Rs 1,50,000 (4 nights; room Rs 32,000).

- Result: **Depends on your Policy Schedule:** room-rent limit / proportionate deduction; co-payment. Best case, if none of these limits applies: insurer pays Rs 0, you pay Rs 1,50,000.
  - initial waiting period (passed): policy age 200 days >= 30 days: passed — `tata_medicare_plus:wording:3.Excl03` p11: "Expenses related to the treatment of any illness within 30 days from the first policy commencement date shall be excluded except claims arising due to an accident, provided the same are covered."
  - room rent (unresolved): the wording defines Room Rent but states no room-rent limit and no proportionate deduction — `tata_medicare_plus:wording:1.i.37` p6: "Room Rent means the amount charged by a Hospital towards Room and Boarding expenses"
  - deductible (applied): deductible Rs 200,000, Rs 0 already used this year: Rs 150,000 stays with the person — `tata_medicare_plus:wording:Preamble` p2: "will only begin when the deductible is exceeded"
  - co-payment (unresolved): no percent stated in the wording
  - sum insured cap (within limit): within the Rs 1,000,000 sum insured left — `tata_medicare_plus:wording:Preamble` p2: "Our liability in aggregate to make payment in respect of any and all Benefits shall belimited to the Sum Insured"
  - UNRESOLVED: room-rent limit / proportionate deduction: the wording defines Room Rent but states no room-rent limit and no proportionate deduction
  - UNRESOLVED: co-payment: the wording states no co-payment percent; a Policy Schedule may show one

- Order of calculation and assumptions: months are compared with days as 1 month = 30.4375 days; order of calculation (room rent, deductible, co-payment, cap) is stated in Care 6.1.6 and Reassure 7.4; this wording does not state an order, so the same order is assumed; sum-insured cap uses the base sum insured passed in; restoration, bonus and top-up benefits are not modelled

### Watch-outs

- **Initial waiting:** 30 days (all illnesses except accident claims; not applicable if Insured Person has Continuous Cove) — `tata_medicare_plus:wording:3.Excl03` p11
- **Pre-existing disease waiting:** 36 months (all; reduced to the extent of prior continuous coverage under portability) — `tata_medicare_plus:wording:3.Excl01` p9
- **Specific-disease waiting:** 24 months (listed conditions, surgeries/treatments (Excl02), not applicable to accident claims); two years (listed treatments (adenoidectomy, tonsillectomy, hysterectomy, joint replacement, cholecys) — `tata_medicare_plus:wording:3.Excl02~1` p10
- **Maternity waiting:** not stated in the documents
- **Exclusion codes extracted:** Excl01 (`3.Excl01`), Excl02 (`3.Excl02~1`), Excl03 (`3.Excl03`), Excl11 (`3.Excl11`). This is the list found by the extraction, not a complete exclusion list; read section 'Exclusions' in the wording.
- **Sub-limits:** Preventive Health Check-up: 1% of previous sum insured, maximum Rs. 10,000/- per policy (payable once after every block of two continuous claim free policy years)
- **Co-payment triggers:** no co-payment percent is stated in the wording (the Policy Schedule may show one)

## 4. Side-by-side

See `reports/P1__comparison.md` for all four policies.

## 5. Limits of this report

- Only what the four public documents state is used; a value that lives in the Policy Schedule is shown as not stated.
- The extraction of parameters was gated for verbatim quotes, but a quote can be correct and its reading still wrong: check the cited page before relying on a line.
- No claim about the 'best' policy is made.
- Decision support on public policy documents. This is not insurance advice.

