# Niva Bupa Aspire: fit report for P3: a family of four (father 42, mother 39, children 8 and 5), Pune

_Decision support on public policy documents. This is not insurance advice._ Report date 2026-11-19.

## 1. Profile and assumptions

- Insured: ages 42, 39, 8, 5, city Pune, family floater, sum insured Rs 10,00,000 (also priced at Rs 15,00,000).
- Stated needs: floater of Rs 10 lakh to Rs 15 lakh; no room-rent cap (eval/personas.md).
- Premiums are the rate-chart base-plan premiums, tax-exclusive, 1 year unless a term is shown. GST on individual and floater health premiums is exempt from 22 Sept 2025 (project rules config), so none is added. Riders and optional benefits are not priced.
- Hospital bills in section 3 are **illustrative inputs** chosen for this project, not figures from any document. They assume the room taken is a Single Private A/C Room (the persona names no room); only Care's room rule uses this.
- Document version: UIN NBHHLIP26049V022526 (wording, CIS and rate chart for this policy must carry the same UIN; Aspire's CIS has a different UIN and is not used).

## 2. Needs checklist

**f1. No room-rent cap** — _covered with conditions_

Eligible room category as specified in Policy Schedule; if a higher room is opted, pro-rated portion of Associated Medical Expenses paid (when a room higher than eligible category is chosen).

- `niva_aspire:wording:6.2.4~1` p28: "(Eligible Room Rent limit / Room Rent actually incurred) * total"
- related clause (retrieved): `niva_aspire:wording:6.2.4~1` p28: "The expenses that are not covered or subsumed into room charges / procedure charges / costs of treatment are placed as Annexure I."
- related clause (retrieved): `niva_aspire:wording:Annexure I~1` p30: "List I – Expenses not covered Sl. No. Item Sl. No. Item Sl. No. Item 1 BABY FOOD 24 ATTENDANT CHARGES 47 LUMBO SACRAL BELT 2 BABY UTILITIES CHARGES 25 EXTRA DIET OF PATIENT (OTHER 48 NIMBUS BED OR WATER OR AIR THAN THAT WHICH FORMS PART BED CHARGES OF BED CHAR"
- related clause (retrieved): `niva_aspire:wording:Annexure I~2` p30: "Item 23 SURCHARGES 46 KNEE IMMOBILIZER/SHOULDER IMMOBILIZER List II – Items that are to be subsumed into Room Charges Sl."

**f2. Rs 10 lakh sum insured on a family floater** — _covered_

Rs 10,00,000 is priced in the rate chart for this profile (cell on page 64).

- rate chart, page 64
- related clause (retrieved): `niva_aspire:wording:4.1.9~1` p10: "Unutilized Base Sum Insured carries forward."
- related clause (retrieved): `niva_aspire:wording:4.1.7.1` p7: "Enjoy unlimited Sum Insured."
- related clause (retrieved): `niva_aspire:wording:4.1.21.3` p16: "Sum Insured Safeguard+:"

**f3. Rs 15 lakh sum insured on a family floater** — _covered_

Rs 15,00,000 is priced in the rate chart for this profile (cell on page 64).

- rate chart, page 64
- related clause (retrieved): `niva_aspire:wording:4.1.9~1` p10: "Unutilized Base Sum Insured carries forward."
- related clause (retrieved): `niva_aspire:wording:4.1.21.3` p16: "Sum Insured Safeguard+:"
- related clause (retrieved): `niva_aspire:wording:4.1.7.1` p7: "Enjoy unlimited Sum Insured."

**f4. Co-payment** — _not stated_

the value is in the Policy Schedule, which is not among the documents.

- `niva_aspire:wording:4.1.16` p14: "It is the percentage of admissible claim amount You would have to bear for every claim, Rest we will pay."
- related clause (retrieved): `niva_aspire:wording:2.1.8` p2: "Co-payment means a cost sharing requirement under a health insurance policy that provides that the policyholder/insured will bear a specified percentage of the admissible claims amount."
- related clause (retrieved): `niva_aspire:wording:4.1.16` p14: "Co-payment will NOT apply to M-iracle, Cash-Bag, WellConsult (OPD), Annual Health Check-up, Live Healthy, Second Medical Opinion, e-consultation, Personal Accident, Hospital Daily Cash, Borderless benefits."
- related clause (retrieved): `niva_aspire:wording:4.1.25.3` p17: "Flat 20% co-payment in case of re-imbursement."

**f5. Initial waiting period before claims start** — _covered with conditions_

30 days (all; not applicable for Accident claims, or if continuous coverage for more than twelve mo).

- `niva_aspire:wording:5.Excl03` p18: "Expenses related to the treatment of any Illness within 30 days from the first Policy commencement date shall be excluded"
- related clause (retrieved): `niva_aspire:wording:5.Excl02~1` p17: "Specified disease/procedure waiting period (Code- Excl02) a."
- related clause (retrieved): `niva_aspire:wording:4.1.17` p14: "You can choose to reduce or increase the Pre-Existing Disease waiting time."
- related clause (retrieved): `niva_aspire:wording:5.Excl02~2` p18: "v. Hemorrhoids, fissure, fistula or abscess of anal and rectal region vi. Hernia of any site or type, vii. Osteoarthritis, joint replacement, osteoporosis, systemic connective tissue disorders, inflammatory polyarthropathies, Rheumatoid Arthritis, gout, interv"

**f6. Pre-existing disease waiting period** — _covered with conditions_

12months/24 months/ 36 months (as per Variant selected).

- `niva_aspire:wording:5.Excl01` p17: "Coverage under the Policy after the expiry of 12months/24 months/ 36 months (as per Variant selected) for any Pre-existing"
- related clause (retrieved): `niva_aspire:wording:4.1.17` p14: "You can choose to reduce or increase the Pre-Existing Disease waiting time."
- related clause (retrieved): `niva_aspire:wording:5.Excl02~1` p17: "Specified disease/procedure waiting period (Code- Excl02) a."
- related clause (retrieved): `niva_aspire:wording:5.Excl01` p17: "Pre-existing Diseases (Code–Excl01):"

**f7. Dependent children (8 and 5) on the floater** — _covered_

the rate chart prices a family of 4 members with this age mix on one floater (cell on page 64); the wording's rules for dependent children (age limits, who counts as a child) are not checked by this line.

- rate chart, page 64
- related clause (retrieved): `niva_aspire:wording:4.1.7.3~2` p9: "e) If the eldest member is no longer part of the Floater plan, then the Floater premium will be calculated as per the original entry age of the eldest member in the policy amongst the remaining members and lock at that age, till a claim is paid. f) If a floate"
- related clause (retrieved): `niva_aspire:wording:4.1.11~2` p12: "This will be (B) from 2nd Policy considered for NOTE: Discount applicable on the Period onwards discount on the member’s premium in Individual sum first renewal. insured policies and on the Policy premium in case of Floater Individual sum insured Floater polic"
- related clause (retrieved): `niva_aspire:wording:4.1.11~1` p11: "Simply walk and earn up to 30% discount at renewal, by downloading the recommended mobile App and get your Health points. 1000 steps will help you earn one health point! Note: Discount is on the individual’s premium in Individual plan and on Floater Policy Pre"

## 3. Costs

### Premium (1 year, tax-exclusive)

| variant | 1-year premium | 3-year premium | rate-chart cell |
|---|---|---|---|
| gold_plus | Rs 18,360 | not available: the rate chart shows 1-year premiums only; multi-year premium is not stated | p64 |
| diamond_plus | Rs 20,986 | not available: the rate chart shows 1-year premiums only; multi-year premium is not stated | p64 |
| platinum_plus | Rs 21,716 | not available: the rate chart shows 1-year premiums only; multi-year premium is not stated | p65 |
| titanium_plus | Rs 21,863 | not available: the rate chart shows 1-year premiums only; multi-year premium is not stated | p65 |

### Premium at Rs 15,00,000 (1 year, tax-exclusive)

| variant | 1-year premium | rate-chart cell |
|---|---|---|
| gold_plus | Rs 25,503 | p64 |
| diamond_plus | Rs 29,005 | p64 |
| platinum_plus | Rs 29,877 | p65 |
| titanium_plus | Rs 30,079 | p65 |

- Chart premiums are inclusive of an unquantified 'First Step Towards Health Insurance' discount (new business only).
- Variants differ in cover (waiting periods, maternity). Compare variants, not just rupees.
- Pune is named in zone4 (rate_chart p82)

### Out of pocket for illustrative hospital bills

**S1. Illness admission 200 days after the start, 4 nights in a suite (room above a single private A/C room, 15,000 a day), no eligible room limit supplied.** Bill Rs 1,78,000 (4 nights; room Rs 60,000).

- Result: **Depends on your Policy Schedule:** room-rent limit; co-payment. Best case, if none of these limits applies: insurer pays Rs 1,78,000, you pay Rs 0.
  - initial waiting period (passed): policy age 200 days >= 30 days: passed — `niva_aspire:wording:5.Excl03` p18: "Expenses related to the treatment of any Illness within 30 days from the first Policy commencement date shall be excluded"
  - room rent (unresolved): eligible room rent is set in the Policy Schedule — `niva_aspire:wording:6.2.4~1` p28: "(Eligible Room Rent limit / Room Rent actually incurred) * total Associated Medical Expenses"
  - deductible (not applicable): no deductible (optional benefit; none supplied)
  - co-payment (unresolved): no percent stated in the wording
  - sum insured cap (within limit): within the Rs 1,000,000 sum insured left — `niva_aspire:wording:4` p6: "A limit or Sum Insured is our maximum liability"
  - UNRESOLVED: room-rent limit: the eligible room rent is in the Policy Schedule (not in the documents); pass schedule={'eligible_room_rent_per_day': ...}
  - UNRESOLVED: co-payment: the wording states no co-payment percent; a Policy Schedule may show one

**S2. The same admission with an illustrative eligible room rent of Rs 10,000 a day supplied as an input (it stands in for the Policy Schedule; it is not a document fact).** Bill Rs 1,78,000 (4 nights; room Rs 60,000).

- Result: **Depends on your Policy Schedule:** co-payment. Best case, if none of these limits applies: insurer pays Rs 1,41,333, you pay Rs 36,667.
  - initial waiting period (passed): policy age 200 days >= 30 days: passed — `niva_aspire:wording:5.Excl03` p18: "Expenses related to the treatment of any Illness within 30 days from the first Policy commencement date shall be excluded"
  - room rent (applied): rent Rs 15,000/day > eligible Rs 10,000/day; associated medical expenses Rs 110,000 x 10,000/15,000 -> Rs 36,666.67 stays with the person; other items are not reduced — `niva_aspire:wording:6.2.4~1` p28: "(Eligible Room Rent limit / Room Rent actually incurred) * total Associated Medical Expenses"
  - deductible (not applicable): no deductible (optional benefit; none supplied)
  - co-payment (unresolved): no percent stated in the wording
  - sum insured cap (within limit): within the Rs 1,000,000 sum insured left — `niva_aspire:wording:4` p6: "A limit or Sum Insured is our maximum liability"
  - UNRESOLVED: co-payment: the wording states no co-payment percent; a Policy Schedule may show one

- Order of calculation and assumptions: months are compared with days as 1 month = 30.4375 days; order of calculation (room rent, deductible, co-payment, cap) is stated in Care 6.1.6 and Reassure 7.4; this wording does not state an order, so the same order is assumed; sum-insured cap uses the base sum insured passed in; restoration, bonus and top-up benefits are not modelled

### Watch-outs

- **Initial waiting:** 30 days (all; not applicable for Accident claims, or if continuous coverage for more than twelve mo) — `niva_aspire:wording:5.Excl03` p18
- **Pre-existing disease waiting:** 12months/24 months/ 36 months (as per Variant selected) — `niva_aspire:wording:5.Excl01` p17
- **Specific-disease waiting:** 24 months/12 months (as per Variant Selected; listed conditions: pancreatitis and stones in biliary/urinary sys); 30-day waiting period (Cancer) — `niva_aspire:wording:5.Excl02~1` p17
- **Maternity waiting:** as per the Variant you have chosen (M-iracle (maternity) benefit, per Variant) — `niva_aspire:wording:4.1.10~2` p11
- **Exclusion codes extracted:** Excl02 (`5.Excl02~1`), Excl03 (`5.Excl03`). This is the list found by the extraction, not a complete exclusion list; read section 'Exclusions' in the wording.
- **Sub-limits:** none stated in the documents
- **room_rent_limit (information only):** Up to Single Private Room for Gold variant; up to Sum Insured for all other variants — `niva_aspire:cis:all~6` p5: "Room Type Capping: Up to Single Private Room for Gold variant and Up to Sum Insured for all other variants" (from the CIS summary (wording prevails)). This CIS has a different UIN from the wording, so the value is not used in any calculation or checklist line.
- **Co-payment triggers:** 0%, 20%, 30%, 40% & 50% options (Borderless optional benefit); 20% (Prescribed Pharmacy on partner network, reimbursement); amount or detail is in a schedule or table that is not in the documents

## 4. Side-by-side

See `reports/P3__comparison.md` for all four policies.

## 5. Limits of this report

- Only what the four public documents state is used; a value that lives in the Policy Schedule is shown as not stated.
- The extraction of parameters was gated for verbatim quotes, but a quote can be correct and its reading still wrong: check the cited page before relying on a line.
- No claim about the 'best' policy is made.
- Decision support on public policy documents. This is not insurance advice.

