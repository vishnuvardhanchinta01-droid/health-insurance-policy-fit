# not_stated audit: rows the owner should decide (C1, 2026-11-19)
Audit: 18 fields recorded as not_stated, searched with the frozen retriever plus a whole-policy scan (data in not_stated_audit.csv). Note: data/parsed/chunks holds wording chunks only (no CIS chunks), so the CIS was not searched; only the wording is covered by this audit.

Confirmed misses (corrected in data/params/corrections_phase456.json): niva_reassure pre/post hospitalisation days (chunks 4.6, 4.7), niva_aspire icu_limit (chunk niva_aspire:wording:4.1.18, p14).

Undecided or judgement calls:
1. niva_reassure room_rent_limit: `niva_reassure:wording:7.4~1` p30 and `4.1` p7 say the eligible room category is "as specified in the Policy Schedule" and pro-rate above it. No figure or category in the documents. Left not_stated (the cost engine already treats it as unresolved).
2. niva_aspire sub_limits: `niva_aspire:wording:4.1.10~1` p10 (adoption tests up to INR 10,000) and `4.1.15` p13 (cash up to 30 days) are benefit-specific amounts, not a general sub-limit list. Left not_stated; say if you want them listed as sub-limits.
3. tata_medicare_plus and care_classic sum_insured_options: the wording gives no list; the options exist only in the rate charts (data/parsed/rates). Left not_stated for the wording.
4. niva_aspire cashless notice hours: `niva_aspire:wording:6.2.4~1`, `6.2.4~2` p28 give no notice hours (website link only). Left not_stated.

## Outcomes (cleanup2 D1 and D3, 2026-11-19)
The CIS chunks (data/parsed/chunks/*_cis.jsonl) were searched in D1 (eval/phase456/cis_audit.csv); new values are in data/params/corrections_cis_phase456.json.
1. ReAssure room rent: the CIS does not state it either. Stays not_stated.
2. Aspire sub-limits: stays not_stated (decision made). The Aspire CIS only lists benefit-specific amounts and room type capping.
3. Tata and Care sum_insured_options: status changed to in_table (corrections_phase456.json) citing the rate chart (Tata pp 1-3: 3L 5L 10L 15L 20L 25L 50L 1Cr; Care p1: 1L 2L 3L 4L 5L 7L 10L 15L 20L 25L). Care's CIS p1 also lists the same options (added as a CIS entry).
4. Aspire cashless notice hours: the Aspire CIS gives only turn-around times (1 hour pre-authorisation, 3 hours final bill), no notice hours. Stays not_stated. For information, Care's CIS (p10) gives 48 hours (emergency) / before 48 hours (planned), now added for Care.
New from the CIS: Care room and ICU limits by sum insured (p9) and cashless notice (p10); ReAssure co-payment NA and deductible NA (p8). Tata: nothing new (ambulance Rs 3,000 and 48-hour notice are already in the wording). Aspire room type capping is recorded as information only: its CIS has another UIN (NBHHLIP26042V022526 vs wording NBHHLIP26049V022526).
