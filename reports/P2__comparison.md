# Comparison: P2: Rahul (31) and Meera (29), planning a child in about 2 years, Hyderabad

_Decision support on public policy documents. This is not insurance advice._ Report date 2026-11-19.

## 1. Profile and assumptions

- Ages 31, 29, Hyderabad, family floater, sum insured Rs 10,00,000; needs: Maternity cover; Rs 10 lakh floater (eval/personas.md).
- Premiums: rate-chart base plan, tax-exclusive, 1 year (3-year where the chart states a multi-year rule). GST exempt for individual/floater policies from 22 Sept 2025 (project config).
- Hospital bills are illustrative inputs, not document facts; they assume a Single Private A/C Room. Tata is priced per deductible variant; Aspire per variant (variants differ in cover).

## 2. Premium side by side

| policy | 1-year premium | 3-year premium | note |
|---|---|---|---|
| Tata AIG Medicare Plus | Rs 1,928 to Rs 7,862 (by variant) | Rs 5,206 to Rs 21,228 | per-person rates with the floater discount from the rate chart (page 1; the chart's own illustration A on page 3 is reproduced by the engine); deductible variants |
| Care Classic (Care Health) | not stated | not stated | the document does not state which member's age prices a floater. If eldest age is assumed: 1-year Rs 11,269, 3-year Rs 31,835 |
| Niva Bupa ReAssure | Rs 18,486 | not stated (the rate chart lists 1-year premiums only: every parsed row has tenure 1 year) | floater priced on the eldest member's age: `niva_reassure:wording:8.16` p35: "The reference of age for calculating the premium for Family Floater Policies shall be the age of the eldest Insured Person." |
| Niva Bupa Aspire | Rs 10,995 to Rs 14,342 (by variant) | not stated (the rate chart lists 1-year premiums only: every parsed row has tenure 1 year) | four variants; floater priced on the eldest member's age: `niva_aspire:wording:6.2.3` p27: "For Floater plan, the age of eldest insured person will be considered for calculating the premium." |

## 3. Needs checklist side by side

| need | Tata AIG Medicare Plus | Care Classic (Care Health) | Niva Bupa ReAssure | Niva Bupa Aspire |
|---|---|---|---|---|
| m1 Maternity cover (delivery expenses) | **excluded**: childbirth and related expenses are an exclusion (Code Excl18) | **covered with conditions**: up to amount specified against this Benefit in the Policy Schedule (Optional Benefit: Maternity and New Bor... | **excluded**: childbirth and related expenses are an exclusion (Code Excl18) | **covered with conditions**: M-iracle Sum Insured as per the Variant you have chosen (per Variant) |
| m2 Maternity waiting period short enough for a child in about 2 years | **excluded**: childbirth and related expenses are an exclusion (Code Excl18) | **covered with conditions**: 24 month (Optional Benefit: Maternity and New Born Baby cover; starts from Policy Start Date or age ); comp... | **excluded**: childbirth and related expenses are an exclusion (Code Excl18) | **covered with conditions**: as per the Variant you have chosen (M-iracle (maternity) benefit, per Variant) |
| m3 Stated amount limit for maternity | **not stated**: Policy has no maternity benefit: childbirth expenses are excluded under Excl18. | **covered with conditions**: up to amount specified against this Benefit in the Policy Schedule (Optional Benefit: Maternity and New Bor... | **not stated**: Chunks show maternity expenses as excluded (Code-Excl18); no maternity benefit or limit is stated. | **covered with conditions**: M-iracle Sum Insured as per the Variant you have chosen (per Variant) |
| m4 Rs 10 lakh sum insured on a family floater | **covered with conditions**: Rs 10,00,000 is priced in the rate chart for this profile (cell on page 1); the chart has per-person rates ... | **covered**: Rs 10,00,000 is a sum-insured option in the rate chart (page 1; family-floater grids only, no individual gr... | **covered**: Rs 10,00,000 is priced in the rate chart for this profile (cell on page 9) | **covered**: Rs 10,00,000 is priced in the rate chart for this profile (cell on page 46) |
| m5 Initial waiting period before claims start | **covered with conditions**: 30 days (all illnesses except accident claims; not applicable if Insured Person has Continuous Cove) | **covered with conditions**: 30 days (all; not applicable for accident claims or if Insured Person has Continuous Coverage for m) | **covered with conditions**: 30 days (all; except claims arising due to an Accident; does not apply if continuous coverage for m) | **covered with conditions**: 30 days (all; not applicable for Accident claims, or if continuous coverage for more than twelve mo) |
| m6 Pre-existing disease waiting period | **covered with conditions**: 36 months (all; reduced to the extent of prior continuous coverage under portability) | **covered with conditions**: 36 months (all (base policy)); 24 months (if the Optional Cover reducing the PED wait period is chosen) | **covered with conditions**: 36 months (all; continuous coverage after inception of first Policy; reduced by prior coverage under ) | **covered with conditions**: 12months/24 months/ 36 months (as per Variant selected) |
| m7 Room-rent limit | **not stated**: the wording defines Room Rent but states no room-rent limit and no proportionate deduction | **covered with conditions**: 1% of the Sum Insured per day of Hospitalization (when Policy Schedule states 'up to 1% of the Sum Insured ... | **not stated**: clause 7.4(d)(i) says Associated Medical Expenses are pro-rated 'in accordance with Section 4.1', but the w... | **covered with conditions**: Eligible room category as specified in Policy Schedule; if a higher room is opted, pro-rated portion of Ass... |
| m8 Co-payment | **not stated**: the documents do not state it | **covered with conditions**: 20% per Claim (first policy issued with entry age 61 years or above (eldest insured for floater)) | **covered with conditions**: NA (no co-payment) (base policy as summarised in the CIS) [from the CIS summary (wording prevails), p8] | **not stated**: the value is in the Policy Schedule, which is not among the documents |

## 4. Out of pocket for the illustrative bills

**S1. Delivery (maternity) 900 days after the start, 3 nights in hospital.** Bill Rs 1,20,000.

| policy | insurer pays | person pays | exact? | what is unresolved |
|---|---|---|---|---|
| Tata AIG Medicare Plus | Rs 0 | Rs 1,20,000 | yes excluded | none |
| Care Classic (Care Health) | best case Rs 1,20,000 | best case Rs 0 | no  | Depends on your Policy Schedule: maternity limit |
| Niva Bupa ReAssure | Rs 0 | Rs 1,20,000 | yes excluded | none |
| Niva Bupa Aspire | unresolved (at most Rs 1,20,000) | unresolved | no unresolved_eligibility | maternity; room-rent limit; co-payment |

**S2. Illness admission 200 days after the start, 4 nights, no pre-existing disease.** Bill Rs 1,50,000.

| policy | insurer pays | person pays | exact? | what is unresolved |
|---|---|---|---|---|
| Tata AIG Medicare Plus | best case Rs 0 | best case Rs 1,50,000 | no  | Depends on your Policy Schedule: room-rent limit / proportionate deduction; co-payment |
| Care Classic (Care Health) | Rs 1,50,000 | Rs 0 | yes  | none |
| Niva Bupa ReAssure | best case Rs 1,50,000 | best case Rs 0 | no  | Depends on your Policy Schedule: room-rent limit / proportionate deduction |
| Niva Bupa Aspire | best case Rs 1,50,000 | best case Rs 0 | no  | Depends on your Policy Schedule: room-rent limit; co-payment |

## 5. Summary (facts, not a recommendation)

- Lowest 1-year premium with a stated figure: **Tata AIG Medicare Plus** (from Rs 1,928). Tata's and Aspire's lowest figures are for their lowest-priced variant (Tata: the highest-deductible variant), so they are not like-for-like.
- Most of the 8 checklist lines answered as covered or covered with conditions: Care Classic (Care Health) (8) with 8 of 8 (a stated restriction such as a waiting period counts as an answered line). Counts: Tata AIG Medicare Plus 3; Care Classic (Care Health) 8; Niva Bupa ReAssure 4; Niva Bupa Aspire 7.
- Some premiums above are 'not stated' or carry an assumption; read the policy files for the reasons.

## 6. Limits

- What the documents do not state: Policy Schedule values (room-rent limit, deductible and co-payment options, maternity amounts), variant-specific waiting periods for Aspire, Care's floater age basis, multi-year premiums for Reassure and Aspire.
- Documents used (UIN per policy): Tata AIG Medicare Plus TATHLIP21253V022021; Care Classic (Care Health) CHIHLIP26048V022526; Niva Bupa ReAssure NBHHLIP26050V042526; Niva Bupa Aspire NBHHLIP26049V022526.
- No 'best policy' is claimed; there is no ground truth for it.
- Decision support on public policy documents. This is not insurance advice.

