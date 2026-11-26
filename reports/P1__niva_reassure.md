# Niva Bupa ReAssure: fit report for P1: Ananya (28), single, no existing conditions, Bengaluru

_Decision support on public policy documents. This is not insurance advice._ Report date 2026-11-19.

## 1. Profile and assumptions

- Insured: ages 28, city Bengaluru, individual policy, sum insured Rs 10,00,000.
- Stated needs: Rs 10 lakh individual cover; lowest premium; no surprises at claim time (eval/personas.md).
- Premiums are the rate-chart base-plan premiums, tax-exclusive, 1 year unless a term is shown. GST on individual and floater health premiums is exempt from 22 Sept 2025 (project rules config), so none is added. Riders and optional benefits are not priced.
- Hospital bills in section 3 are **illustrative inputs** chosen for this project, not figures from any document. They assume the room taken is a Single Private A/C Room (the persona names no room); only Care's room rule uses this.
- Document version: UIN NBHHLIP26050V042526 (wording, CIS and rate chart for this policy must carry the same UIN; Aspire's CIS has a different UIN and is not used).

## 2. Needs checklist

**a1. Rs 10 lakh individual sum insured, priced in the rate chart (lowest premium: see the premium tables)** — _covered_

Rs 10,00,000 is priced in the rate chart for this profile (cell on page 1).

- rate chart, page 1
- related clause (retrieved): `niva_reassure:wording:Annexure I~1` p37: "Plan Type (all limits in Rs unless defined as percentage) Individual / Family Floater Base Sum Insured 3 lacs 4 lacs 5 lacs 7.5 lacs 10 lacs 12.5 lacs 15 lacs 20 lacs 25 lacs 50 lacs 75 lacs 100 lacs Benefits Inpatient Care Covered up to Sum Insured Day Care T"
- related clause (retrieved): `niva_reassure:wording:Annexure I~2` p37: "Plan Type (all limits in Personal Accident cover will be equal to 5 times of Base Sum Insured;"
- related clause (retrieved): `niva_reassure:wording:3.2.22` p7: "In case of Individual Policy, Sum Insured means the total of the Base Sum Insured, Loyalty Additions, and Sum Insured Safeguard/Safeguard+ (if applicable) for that Insured Person."

**a2. Co-payment (no surprises at claim time)** — _covered with conditions_

NA (no co-payment) (base policy as summarised in the CIS) [from the CIS summary (wording prevails), p8].

- `niva_reassure:cis:all~8` p8: "Co-payment – NA" (from the CIS summary (wording prevails))
- related clause (retrieved): `niva_reassure:wording:3.1.7` p2: "Co-payment means a cost-sharing requirement under a health insurance policy that provides that the Policyholder/insured will bear a specified percentage of the admissible claim amount."
- related clause (retrieved): `niva_reassure:wording:7.4~1` p30: "Co-payment (if applicable) as specified in the Policy Schedule shall be applicable on the amount payable by Us."
- related clause (retrieved): `niva_reassure:wording:8.30` p36: "lf the insured person has opted for Payment of Premium on an instalment basis i.e. Half Yearly, Quarterly or Monthly, as mentioned in the policy Schedule/Certificate of insurance, the following Conditions shall apply (notwithstanding any terms contrary elsewhe"

**a3. Room-rent limit** — _not stated_

clause 7.4(d)(i) says Associated Medical Expenses are pro-rated 'in accordance with Section 4.1', but the wording gives no formula or definition of the expenses and the eligible limit is in the Policy Schedule.

- related clause (retrieved): `niva_reassure:wording:3.1.41` p5: "Room Rent means the amount charged by a Hospital towards Room and Boarding expenses and shall include the associated medical expenses."
- related clause (retrieved): `niva_reassure:wording:Annexure II~3` p40: "List I – Expenses not covered Sl. No. Item Sl. No. Item Sl. No. Item 8 GAUZE 16 X-RAY FILM List IV – Items that are to be subsumed into costs of treatment Sl. No. Item Sl. No. Item Sl. No. Item 1 ADMISSION/REGISTRATION CHARGES 7 INFUSION PUMP– COST 13 MOUTH PA"
- related clause (retrieved): `niva_reassure:wording:4` p7: "The expenses that are not covered or subsumed into room charges / procedure charges / costs of treatment are placed as Annexure II c."

**a4. Sub-limits on specific treatments** — _covered with conditions_

Rs. 1Lac on few robotic surgeries (Modern treatments (Section 4.5)); Rs.2,000 per hospitalization (Emergency Ambulance); Rs. 2.5 Lacs (Air Ambulance, reimbursement claim (cashless up to Sum Insured)).

- `niva_reassure:wording:Annexure I~1` p37: "Modern treatments Covered up to Sum Insured with sub-limit of Rs. 1Lac on few robotic surgeries"
- `niva_reassure:wording:Annexure I~1` p37: "Emergency Ambulance Covered upto Rs.2,000 per hospitalization"
- related clause (retrieved): `niva_reassure:wording:Annexure I~2` p37: "Plan Type (all limits in Personal Accident cover will be equal to 5 times of Base Sum Insured;"
- related clause (retrieved): `niva_reassure:wording:5.5` p22: "If opted, will remove the sub-limit of INR 1,00,000 from the Modern Treatment benefit (Section 4.5), enhancing the limit for the benefit up to Base Sum Insured."
- related clause (retrieved): `niva_reassure:wording:Annexure I~1` p37: "Plan Type (all limits in Rs unless defined as percentage) Individual / Family Floater Base Sum Insured 3 lacs 4 lacs 5 lacs 7.5 lacs 10 lacs 12.5 lacs 15 lacs 20 lacs 25 lacs 50 lacs 75 lacs 100 lacs Benefits Inpatient Care Covered up to Sum Insured Day Care T"

**a5. Initial waiting period before claims start** — _covered with conditions_

30 days (all; except claims arising due to an Accident; does not apply if continuous coverage for m).

- `niva_reassure:wording:6.Excl03` p23: "Expenses related to the treatment of any Illness within 30 days from the first Policy commencement date shall be excluded except claims arising due to an Accident, provided the same are covered."
- related clause (retrieved): `niva_reassure:wording:6.Excl02~1` p22: "Specified disease/procedure waiting period- Code- Excl02 a."
- related clause (retrieved): `niva_reassure:wording:6.Excl02~2` p23: "e. Hemorrhoids, fissure, fistula or abscess of anal and rectal region f. Hernia of any site or type, g. Osteoarthritis, joint replacement, osteoporosis, systemic connective tissue disorders, inflammatory polyarthropathies, Rheumatoid Arthritis, gout, intervert"
- related clause (retrieved): `niva_reassure:wording:3.1.43` p5: "Specific Waiting period means a period up to 36 months from the commencement of a health insurance policy during which period specified diseases/treatments (except due to an accident) are not covered."

**a6. Pre-existing disease waiting period** — _covered with conditions_

36 months (all; continuous coverage after inception of first Policy; reduced by prior coverage under ).

- `niva_reassure:wording:6.Excl01` p22: "shall be excluded until the expiry of 36 mo nths of continuous coverage after the date of inception of the first Policy ."
- related clause (retrieved): `niva_reassure:wording:6.Excl02~1` p22: "Specified disease/procedure waiting period- Code- Excl02 a."
- related clause (retrieved): `niva_reassure:wording:6.Excl01` p22: "Pre-existing Diseases (Code–Excl01):"
- related clause (retrieved): `niva_reassure:wording:6.Excl02~2` p23: "e. Hemorrhoids, fissure, fistula or abscess of anal and rectal region f. Hernia of any site or type, g. Osteoarthritis, joint replacement, osteoporosis, systemic connective tissue disorders, inflammatory polyarthropathies, Rheumatoid Arthritis, gout, intervert"

**a7. Cashless intimation rule (notice before or after admission)** — _covered with conditions_

within 48 hours of admission to the Hospital or before discharge, whichever is earlier (reimbursement claims (written notice)).

- `niva_reassure:wording:7.2~3` p28: "within 48 hours of admission to the Hospital or before discharge from the Hospital, whichever is earlier"
- related clause (retrieved): `niva_reassure:wording:7.2~3` p28: "Reauthorization Cashless Facility will be provided subject to re-authorization if requested for either change in the line of treatment or in the diagnosis or for any procedure carried out on the incidental diagnosis/finding prior to the discharge from the Hosp"
- related clause (retrieved): `niva_reassure:wording:7.5` p30: "claims process for Section 4.10 (Air Ambulance), if availed on Cashless Facility:"
- related clause (retrieved): `niva_reassure:wording:7.7` p31: "a. The Insured Person shall seek appointment by contacting Our Service Provider. b. Our Service Provider will facilitate Your appointment. c. Reports of the medical tests can be collected directly from the Service Provider."

## 3. Costs

### Premium (1 year, tax-exclusive)

| variant | 1-year premium | 3-year premium | rate-chart cell |
|---|---|---|---|
| base | Rs 11,282 | not available: the rate chart shows 1-year premiums only; multi-year premium is not stated | p1 |

- Bengaluru is not named in any zone list, so 'rest of India' (zone3) applies

### Out of pocket for illustrative hospital bills

**S1. Illness admission 200 days after the start, 4 nights in a single private A/C room, no pre-existing disease.** Bill Rs 1,50,000 (4 nights; room Rs 32,000).

- Result: **Depends on your Policy Schedule:** room-rent limit / proportionate deduction. Best case, if none of these limits applies: insurer pays Rs 1,50,000, you pay Rs 0.
  - initial waiting period (passed): policy age 200 days >= 30 days: passed — `niva_reassure:wording:6.Excl03` p23: "Expenses related to the treatment of any Illness within 30 days from the first Policy commencement date shall be excluded except claims arising due to an Accident, provided the same are covered."
  - room rent (unresolved): clause 7.4(d)(i) says Associated Medical Expenses are pro-rated 'in accordance with Section 4.1', but the wording gives no formula or definition of the expenses and the eligible limit is in the Policy Schedule — `niva_reassure:wording:7.4~1` p30: "the Associated Medical Expenses payable shall be pro-rated as per the applicable limits"
  - deductible (not applicable): the CIS summary says no annual aggregate deductible (NA); the wording says 'if applicable' in the Policy Schedule — `niva_reassure:cis:all~8` p8: "Annual Aggregate Deductible - NA" (from the CIS summary (wording prevails))
  - co-payment (not applicable): the CIS summary says no co-payment (NA); the wording says 'if applicable' in the Policy Schedule — `niva_reassure:cis:all~8` p8: "Co-payment – NA" (from the CIS summary (wording prevails))
  - sum insured cap (within limit): within the Rs 1,000,000 sum insured left — `niva_reassure:wording:3.2.22` p7: "Our maximum, total and cumulative liability for all claims during the Policy Year in respect of the Insured Person will be Sum Insured"
  - UNRESOLVED: room-rent limit / proportionate deduction: clause 7.4(d)(i) says Associated Medical Expenses are pro-rated 'in accordance with Section 4.1', but the wording gives no formula or definition of the expenses and the eligible limit is in the Policy Schedule

- Order of calculation and assumptions: months are compared with days as 1 month = 30.4375 days; sum-insured cap uses the base sum insured passed in; restoration, bonus and top-up benefits are not modelled

### Watch-outs

- **Initial waiting:** 30 days (all; except claims arising due to an Accident; does not apply if continuous coverage for m) — `niva_reassure:wording:6.Excl03` p23
- **Pre-existing disease waiting:** 36 months (all; continuous coverage after inception of first Policy; reduced by prior coverage under ) — `niva_reassure:wording:6.Excl01` p22
- **Specific-disease waiting:** 24 months (Listed conditions (pancreatitis and stones in biliary and urinary system; cataract, glauco) — `niva_reassure:wording:6.Excl02~1` p22
- **Maternity waiting:** not stated in the documents
- **Exclusion codes extracted:** Excl02 (`6.Excl02~1`), Excl11 (`6.Excl11`). This is the list found by the extraction, not a complete exclusion list; read section 'Exclusions' in the wording.
- **Sub-limits:** Rs. 1Lac on few robotic surgeries (Modern treatments (Section 4.5)); Rs.2,000 per hospitalization (Emergency Ambulance); Rs. 2.5 Lacs (Air Ambulance, reimbursement claim (cashless up to Sum Insured)); up to Rs. 500 for every Rs. 1 Lac Sum Insured (Individual policy: maximum Rs. 5,000 per Insured; Family Floater policy: maximum Rs. 10,000 per policy) (Health Check-up)
- **Co-payment triggers:** NA (no co-payment) (base policy as summarised in the CIS) [from the CIS summary (wording prevails), p8]

## 4. Side-by-side

See `reports/P1__comparison.md` for all four policies.

## 5. Limits of this report

- Only what the four public documents state is used; a value that lives in the Policy Schedule is shown as not stated.
- The extraction of parameters was gated for verbatim quotes, but a quote can be correct and its reading still wrong: check the cited page before relying on a line.
- No claim about the 'best' policy is made.
- Decision support on public policy documents. This is not insurance advice.

