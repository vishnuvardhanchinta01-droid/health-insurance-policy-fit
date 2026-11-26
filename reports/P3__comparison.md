# Comparison: P3: a family of four (father 42, mother 39, children 8 and 5), Pune

_Decision support on public policy documents. This is not insurance advice._ Report date 2026-11-19.

## 1. Profile and assumptions

- Ages 42, 39, 8, 5, Pune, family floater, sum insured Rs 10,00,000 (also priced at Rs 15,00,000); needs: floater of Rs 10 lakh to Rs 15 lakh; no room-rent cap (eval/personas.md).
- Premiums: rate-chart base plan, tax-exclusive, 1 year (3-year where the chart states a multi-year rule). GST exempt for individual/floater policies from 22 Sept 2025 (project config).
- Hospital bills are illustrative inputs, not document facts; they assume a Single Private A/C Room. Tata is priced per deductible variant; Aspire per variant (variants differ in cover).

## 2. Premium side by side

| policy | 1-year premium | 3-year premium | note |
|---|---|---|---|
| Tata AIG Medicare Plus | Rs 3,339 to Rs 11,793 (by variant) | Rs 9,015 to Rs 31,840 | per-person rates with the floater discount from the rate chart (page 1; the chart's own illustration A on page 3 is reproduced by the engine); deductible variants |
| Care Classic (Care Health) | not available | not available | the document does not state which member's age prices a floater. If eldest age is assumed: 1-year Rs 22,710, 3-year Rs 64,156 |
| Niva Bupa ReAssure | Rs 31,870 | not stated (the rate chart lists 1-year premiums only: every parsed row has tenure 1 year) | floater priced on the eldest member's age: `niva_reassure:wording:8.16` p35: "The reference of age for calculating the premium for Family Floater Policies shall be the age of the eldest Insured Person." |
| Niva Bupa Aspire | Rs 18,360 to Rs 21,863 (by variant) | not stated (the rate chart lists 1-year premiums only: every parsed row has tenure 1 year) | four variants; floater priced on the eldest member's age: `niva_aspire:wording:6.2.3` p27: "For Floater plan, the age of eldest insured person will be considered for calculating the premium." |

Premium at Rs 15,00,000 (1 year, tax-exclusive):

| policy | 1-year premium | note |
|---|---|---|
| Tata AIG Medicare Plus | Rs 4,541 to Rs 13,444 (by variant) |  |
| Care Classic (Care Health) | not available | the document does not state which member's age prices a floater. If eldest age is assumed: 1-year Rs 28,450 |
| Niva Bupa ReAssure | Rs 42,124 |  |
| Niva Bupa Aspire | Rs 25,503 to Rs 30,079 (by variant) |  |

## 3. Needs checklist side by side

| need | Tata AIG Medicare Plus | Care Classic (Care Health) | Niva Bupa ReAssure | Niva Bupa Aspire |
|---|---|---|---|---|
| f1 No room-rent cap | **not stated**: the wording defines Room Rent but states no room-rent limit and no proportionate deduction | **covered with conditions**: 1% of the Sum Insured per day of Hospitalization (when Policy Schedule states 'up to 1% of the Sum Insured ... | **not stated**: clause 7.4(d)(i) says Associated Medical Expenses are pro-rated 'in accordance with Section 4.1', but the w... | **covered with conditions**: Eligible room category as specified in Policy Schedule; if a higher room is opted, pro-rated portion of Ass... |
| f2 Rs 10 lakh sum insured on a family floater | **covered with conditions**: Rs 10,00,000 is priced in the rate chart for this profile (cell on page 1); the chart has per-person rates ... | **covered**: Rs 10,00,000 is a sum-insured option in the rate chart (page 1; family-floater grids only, no individual gr... | **covered**: Rs 10,00,000 is priced in the rate chart for this profile (cell on page 12) | **covered**: Rs 10,00,000 is priced in the rate chart for this profile (cell on page 64) |
| f3 Rs 15 lakh sum insured on a family floater | **covered with conditions**: Rs 15,00,000 is priced in the rate chart for this profile (cell on page 1); the chart has per-person rates ... | **covered**: Rs 15,00,000 is a sum-insured option in the rate chart (page 1; family-floater grids only, no individual gr... | **covered**: Rs 15,00,000 is priced in the rate chart for this profile (cell on page 12) | **covered**: Rs 15,00,000 is priced in the rate chart for this profile (cell on page 64) |
| f4 Co-payment | **not stated**: the documents do not state it | **covered with conditions**: 20% per Claim (first policy issued with entry age 61 years or above (eldest insured for floater)) | **covered with conditions**: NA (no co-payment) (base policy as summarised in the CIS) [from the CIS summary (wording prevails), p8] | **not stated**: the value is in the Policy Schedule, which is not among the documents |
| f5 Initial waiting period before claims start | **covered with conditions**: 30 days (all illnesses except accident claims; not applicable if Insured Person has Continuous Cove) | **covered with conditions**: 30 days (all; not applicable for accident claims or if Insured Person has Continuous Coverage for m) | **covered with conditions**: 30 days (all; except claims arising due to an Accident; does not apply if continuous coverage for m) | **covered with conditions**: 30 days (all; not applicable for Accident claims, or if continuous coverage for more than twelve mo) |
| f6 Pre-existing disease waiting period | **covered with conditions**: 36 months (all; reduced to the extent of prior continuous coverage under portability) | **covered with conditions**: 36 months (all (base policy)); 24 months (if the Optional Cover reducing the PED wait period is chosen) | **covered with conditions**: 36 months (all; continuous coverage after inception of first Policy; reduced by prior coverage under ) | **covered with conditions**: 12months/24 months/ 36 months (as per Variant selected) |
| f7 Dependent children (8 and 5) on the floater | **covered**: the rate chart prices a family of 4 members with this age mix on one floater (cell on page 1); the wording'... | **covered**: the rate chart prices a family of 4 members with this age mix on one floater (cell on page 1); the wording'... | **covered**: the rate chart prices a family of 4 members with this age mix on one floater (cell on page 12); the wording... | **covered**: the rate chart prices a family of 4 members with this age mix on one floater (cell on page 64); the wording... |

## 4. Out of pocket for the illustrative bills

**S1. Illness admission 200 days after the start, 4 nights in a suite (room above a single private A/C room, 15,000 a day), no eligible room limit supplied.** Bill Rs 1,78,000.

| policy | insurer pays | person pays | exact? | what is unresolved |
|---|---|---|---|---|
| Tata AIG Medicare Plus | best case Rs 0 | best case Rs 1,78,000 | no  | Depends on your Policy Schedule: room-rent limit / proportionate deduction; co-payment |
| Care Classic (Care Health) | best case Rs 1,78,000 | best case Rs 0 | no  | Depends on your Policy Schedule: room-rent limit |
| Niva Bupa ReAssure | best case Rs 1,78,000 | best case Rs 0 | no  | Depends on your Policy Schedule: room-rent limit / proportionate deduction |
| Niva Bupa Aspire | best case Rs 1,78,000 | best case Rs 0 | no  | Depends on your Policy Schedule: room-rent limit; co-payment |

**S2. The same admission with an illustrative eligible room rent of Rs 10,000 a day supplied as an input (it stands in for the Policy Schedule; it is not a document fact).** Bill Rs 1,78,000.

| policy | insurer pays | person pays | exact? | what is unresolved |
|---|---|---|---|---|
| Tata AIG Medicare Plus | best case Rs 0 | best case Rs 1,78,000 | no  | Depends on your Policy Schedule: room-rent limit / proportionate deduction; co-payment |
| Care Classic (Care Health) | Rs 1,41,333 | Rs 36,667 | yes  | none |
| Niva Bupa ReAssure | best case Rs 1,78,000 | best case Rs 0 | no  | Depends on your Policy Schedule: room-rent limit / proportionate deduction |
| Niva Bupa Aspire | best case Rs 1,41,333 | best case Rs 36,667 | no  | Depends on your Policy Schedule: co-payment |

## 5. Summary (facts, not a recommendation)

- Lowest 1-year premium with a stated figure: **Tata AIG Medicare Plus** (from Rs 3,339). Tata's and Aspire's lowest figures are for their lowest-priced variant (Tata: the highest-deductible variant), so they are not like-for-like.
- Most of the 7 checklist lines answered as covered or covered with conditions: Care Classic (Care Health) (7) with 7 of 7 (a stated restriction such as a waiting period counts as an answered line). Counts: Tata AIG Medicare Plus 5; Care Classic (Care Health) 7; Niva Bupa ReAssure 6; Niva Bupa Aspire 6.
- Some premiums above are 'not stated' or carry an assumption; read the policy files for the reasons.

## 6. Limits

- What the documents do not state: Policy Schedule values (room-rent limit, deductible and co-payment options, maternity amounts), variant-specific waiting periods for Aspire, Care's floater age basis, multi-year premiums for Reassure and Aspire.
- Documents used (UIN per policy): Tata AIG Medicare Plus TATHLIP21253V022021; Care Classic (Care Health) CHIHLIP26048V022526; Niva Bupa ReAssure NBHHLIP26050V042526; Niva Bupa Aspire NBHHLIP26049V022526.
- No 'best policy' is claimed; there is no ground truth for it.
- Decision support on public policy documents. This is not insurance advice.

