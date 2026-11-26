#!/usr/bin/env python3
"""Phase 1, step 8: recall-ceiling check, written by hand-picked evidence, no LLM.

For 10 non-abstention questions of eval/questions.csv, each fact the answer needs is paired with the chunk that
holds it and a verbatim quote. The script CHECKS every row mechanically: the quote must occur (whitespace
normalised, exact otherwise) inside the named chunk, and it counts how many other chunks of that policy contain
the same words. A fact that is in no wording chunk (a rate-chart option, or something the document does not say)
has an empty chunk id and says why. The owner confirms the gold chunks (column owner_confirmed).

Questions about Activ One MAX (ABHI) are not used: ABHI documents stay closed until step 9, and the questions that
name it (2, 4, 12, 15) are skipped; in questions that compare "the three policies" only the Care and Tata parts
are covered. ReAssure and Aspire appear in no question of eval/questions.csv.

Run:  .venv/bin/python scripts/phase1/gold_ceiling.py     -> writes eval/gold_ceiling.csv and prints the summary
"""
import csv
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
OUT = ROOT / "eval" / "gold_ceiling.csv"

# (qid, policy, fact the answer needs, chunk id suffix or None, verbatim quote or "", note)
ROWS = [
    # 1  Care: waiting period for pre-existing diseases
    (1, "care_classic", "PED waiting period: 36 months of continuous coverage", "4.Excl01",
     "excluded until the expiry of 36 months of continuous coverage after the date of inception of the first policy with insurer", ""),
    (1, "care_classic", "what counts as pre-existing (definition, 36 months look-back)", "2.1.37",
     "not more than 36 months prior to the date of commencement of the policy", "supporting; chunk is suspect (letter-spaced words elsewhere in it)"),
    # 3  Tata: waiting period for pre-existing diseases
    (3, "tata_medicare_plus", "PED waiting period: 36 months of continuous coverage", "3.Excl01",
     "shall be excluded until the expiry of 36 months of continuous coverage after the date of inception of the first policy with us", ""),
    (3, "tata_medicare_plus", "what counts as pre-existing (definition, 36 months look-back)", "1.i.30",
     "not more than 36 months prior to the date of commencement of the policy", "supporting"),
    # 5  Care: room-rent limit and effect on the bill
    (5, "care_classic", "room-rent limit when the schedule says 1% of SI per day", "3.1.1~5",
     "limited to 1% of the Sum Insured per day of Hospitalization", "the limit that applies to the insured is in the Policy Schedule, not in the wording"),
    (5, "care_classic", "effect on the rest of the bill: ratable proportion of associated medical expenses", "3.1.1~5",
     "shall bear the ratable proportion of the total Associate Medical Expenses", ""),
    (5, "care_classic", "order of applying the room-rent pro-rating in a claim", "6.1.6",
     "the Associate Medical Expenses payable shall be pro-rated as per the applicable limits", ""),
    # 6  Tata: how the deductible works, options offered
    (6, "tata_medicare_plus", "what a deductible is: a rupee amount the insurer is not liable for", "1.i.12",
     "will not be liable for a specified rupee amount in case of indemnity policies", ""),
    (6, "tata_medicare_plus", "liability starts only when the deductible is exceeded", "Preamble",
     "will only begin when the deductible is exceeded", ""),
    (6, "tata_medicare_plus", "deductible can be changed only at renewal", "4.20",
     "Sum Insured and/or Deductible can be changed only at the time of renewal", "OCR chunk (mixed sources)"),
    (6, "tata_medicare_plus", "which deductible options are offered (2/3/5/10/15/20 lakh)", None, "",
     "NOT IN ANY WORDING CHUNK: the options are the six variants of the rate chart (data/parsed/rates), the wording only says 'as specified in the Policy Schedule'. Checked in the raw rate_chart.pdf: exactly six 'Deductible Amount (Rs.)' tables, 2 Lac and 3 Lac (p1), 5, 10, 15 Lac (p2), 20 Lac (p3). The CIS (row 8, p3) only says 'Deductible: As specified in Section No. 4 of this document'"),
    # 7  maternity, per policy (Care, Tata)
    (7, "care_classic", "maternity is excluded under the base cover", "4.Excl18",
     "Medical treatment expenses traceable to childbirth (including complicated deliveries and caesarean sections incurred during hospitalization) except ectopic pregnancy", ""),
    (7, "care_classic", "optional Maternity & New Born cover exists; delivery only after a 24-month waiting period", "3.2.14~1",
     "The delivery shall occur after the completion of the 24 month waiting period under this Benefit", "the clause is split over 3.2.14~1/~2; the waiting period is in ~1"),
    (7, "tata_medicare_plus", "maternity is excluded", "3.Excl18",
     "Medical treatment expenses traceable to childbirth (including complicated deliveries and caesarean sections incurred during hospitalization) except ectopic pregnancy", "OCR chunk; Tata has no maternity benefit in the wording"),
    # 8  diabetes: waiting and co-pay (Care, Tata)
    (8, "care_classic", "diabetes is a pre-existing disease: 36-month waiting period", "4.Excl01",
     "excluded until the expiry of 36 months of continuous coverage after the date of inception of the first policy with insurer", "diabetes is not named here; it follows from PED"),
    (8, "care_classic", "optional cover waives the PED wait for diabetes", "3.2.10",
     "waiting period shall be waived off on Diabetes/ Hypertension/ Hyperlipidimia/ Asthma", ""),
    (8, "care_classic", "optional cover reduces the PED wait from 36 to 24 months", "3.2.16",
     "reduces the applicable wait period of 36 months for Claims related to Pre- existing diseases, to 24 months", ""),
    (8, "care_classic", "co-payment of 20% when the eldest insured is 61 or above", "3~2",
     "shall bear a Co-payment of 20% per Claim", "chunk is suspect (letter-spaced words elsewhere in it)"),
    (8, "tata_medicare_plus", "diabetes is a pre-existing disease: 36-month waiting period", "3.Excl01",
     "shall be excluded until the expiry of 36 months of continuous coverage after the date of inception of the first policy with us", "diabetes is not named here; it follows from PED"),
    (8, "tata_medicare_plus", "is there any co-payment", None, "",
     "ABSENCE: no Tata wording chunk contains 'co-pay' or 'co-payment'; the answer is 'not stated', which no chunk can prove. CIS checked (chunks and raw pdf): row 8 iii defines Co-Payment and lists only 'Optional Cover: Global Cover: Up to Sum Insured', no percentage co-pay; row 12 says generically that policies are 'subject to all limits, sub limits, co-payments, deductibles as per the policy contract'. Rate chart: no co-pay. So 'no stated co-pay', but the CIS never says 'none'"),
    # 9  room-rent cap (Care, Tata)
    (9, "care_classic", "a room-rent cap exists (schedule-defined) and what happens above it", "3.1.1~5",
     "shall bear the ratable proportion of the total Associate Medical Expenses", ""),
    (9, "care_classic", "cap values: 1% of SI per day, or Single Private AC Room", "3.1.1~5",
     "limited to 1% of the Sum Insured per day of Hospitalization", ""),
    (9, "tata_medicare_plus", "Tata: only the definition of Room Rent; no cap clause", "1.i.37",
     "Room Rent means the amount charged by a Hospital towards Room and Boarding expenses", "ABSENCE of a cap: 'room rent' occurs in no other Tata wording chunk. CIS (chunks and raw pdf) and rate chart: no 'room rent' at all"),
    # 10  co-pay / deductible / sub-limit that could reduce a payout (Care, Tata)
    (10, "care_classic", "co-payment of 20% for age 61 and above", "3~2",
     "shall bear a Co-payment of 20% per Claim", "chunk is suspect"),
    (10, "care_classic", "Smart Select: 20% co-payment outside the listed hospitals", "3.2.1",
     "bear a Co- Payment of 20% on each and every Claim", "optional benefit; chunk is suspect"),
    (10, "care_classic", "sub-limits on listed treatments (optional benefit)", "3.2.8",
     "there shall be sub-limits on listed treatments and procedures", "optional benefit; chunk is suspect"),
    (10, "care_classic", "room-rent proportionate deduction", "3.1.1~5",
     "shall bear the ratable proportion of the total Associate Medical Expenses", ""),
    (10, "tata_medicare_plus", "a claim within the deductible is excluded", "3.ii.2",
     "Any claim within the deductible limit as specified in the policy schedule", "OCR chunk; this is a list item inside a long Specific Exclusions list"),
    (10, "tata_medicare_plus", "benefits start only above the deductible", "Preamble",
     "will only begin when the deductible is exceeded", ""),
    # 14  Care: knee replacement, Rs 3,00,000 bill, room Rs 6,000/day for 4 days
    (14, "care_classic", "room above the eligible room: associated expenses pro-rated", "3.1.1~5",
     "shall bear the ratable proportion of the total Associate Medical Expenses", ""),
    (14, "care_classic", "order: room pro-rating, then deductible, then co-payment, then sub-limits", "6.1.6",
     "(iii) Co-payment (if applicable) shall be applicable on the admissible claim amount payable by the Company", ""),
    (14, "care_classic", "joint replacement is under the specific waiting period", "4.Excl02~3",
     "Surgery(unless caused by accident), Arthroscopic Knee Surgeries", "the 24-month statement is in a DIFFERENT piece (4.Excl02~1): the answer needs two chunks; chunk is suspect"),
    (14, "care_classic", "24 months waiting period for the listed conditions", "4.Excl02~1",
     "shall be excluded until the expiry of 24 months of continuous coverage", "second piece of the same clause"),
    (14, "care_classic", "optional sub-limit on Total Knee Replacement", "3.2.8",
     "Treatment of Total Knee Replacement", "optional benefit; chunk is suspect"),
    (14, "care_classic", "age 61+ co-payment of 20% (if it applies to the family member)", "3~2",
     "shall bear a Co-payment of 20% per Claim", "conditional on age"),
    # 19  multi: PED waiting and room-rent terms in one table (Care, Tata)
    (19, "care_classic", "PED waiting period", "4.Excl01",
     "excluded until the expiry of 36 months of continuous coverage after the date of inception of the first policy with insurer", ""),
    (19, "tata_medicare_plus", "PED waiting period", "3.Excl01",
     "shall be excluded until the expiry of 36 months of continuous coverage after the date of inception of the first policy with us", ""),
    (19, "care_classic", "room-rent terms", "3.1.1~5",
     "limited to 1% of the Sum Insured per day of Hospitalization", ""),
    (19, "tata_medicare_plus", "room-rent terms: definition only, no cap", "1.i.37",
     "Room Rent means the amount charged by a Hospital towards Room and Boarding expenses", "ABSENCE of a cap; 'room rent' appears nowhere in the Tata CIS or rate chart either"),
]

COLUMNS = ["qid", "type", "question", "policy_id", "fact_needed", "gold_chunk_id", "page_start", "page_end",
           "answer_quote", "quote_in_this_chunk", "other_chunks_with_quote", "text_quality", "ocr_source",
           "owner_confirmed", "notes"]


def norm(t):
    return " ".join(t.split())


def main():
    questions = {int(r["id"]): r for r in csv.DictReader(open(ROOT / "eval" / "questions.csv"))}
    chunks = {}
    for pid in ("care_classic", "tata_medicare_plus"):
        chunks[pid] = {c["chunk_id"].split(":", 2)[2]: c for c in map(json.loads, open(ROOT / "data/parsed/chunks" / f"{pid}.jsonl"))}
    out, status = [], defaultdict(list)
    for qid, pid, fact, cid, quote, note in ROWS:
        q = questions[qid]
        row = {"qid": qid, "type": q["type"], "question": q["question"], "policy_id": pid, "fact_needed": fact,
               "gold_chunk_id": "", "page_start": "", "page_end": "", "answer_quote": quote,
               "quote_in_this_chunk": "", "other_chunks_with_quote": "", "text_quality": "", "ocr_source": "",
               "owner_confirmed": "", "notes": note}
        if cid is None:
            row["quote_in_this_chunk"] = "n/a"
            status[qid].append("no chunk")
        else:
            c = chunks[pid][cid]
            ok = norm(quote) in norm(c["text"])
            row.update({"gold_chunk_id": c["chunk_id"], "page_start": c["page_start"], "page_end": c["page_end"],
                        "quote_in_this_chunk": "yes" if ok else "NO",
                        "other_chunks_with_quote": sum(1 for k, o in chunks[pid].items()
                                                       if k != cid and norm(quote) in norm(o["text"])),
                        "text_quality": c["text_quality"], "ocr_source": c.get("ocr_source") or ""})
            status[qid].append("intact" if ok else "MISSING")
        out.append(row)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(out)
    print(f"wrote {OUT.relative_to(ROOT)}: {len(out)} rows, {len(status)} questions")
    for qid in sorted(status):
        s = status[qid]
        print(f"  Q{qid:<3} {questions[qid]['type']:6} facts: {len(s):2}  intact in one chunk: {s.count('intact'):2}  "
              f"not in a wording chunk: {s.count('no chunk')}  quote NOT found: {s.count('MISSING')}")
    bad = [r for r in out if r["quote_in_this_chunk"] == "NO"]
    if bad:
        print("\nQUOTES NOT FOUND IN THEIR CHUNK:")
        for r in bad:
            print(f"  Q{r['qid']} {r['gold_chunk_id']}: {r['answer_quote'][:80]!r}")
    return not bad


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
