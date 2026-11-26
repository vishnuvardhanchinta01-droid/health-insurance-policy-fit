#!/usr/bin/env python3
"""Step 1b: agreement between the blind re-extraction and data/params, on the sampled fields.
Two entries lists agree when (a) both say not_stated, or both say something is stated, and
(b) when stated, the set of numbers in the values is the same. Fields with no blind output are
reported as 'missing' and left out of the denominator (the blind agent never wrote them).
  .venv/bin/python scripts/params/blind_agreement.py"""
import csv, json, re
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
IO = ROOT / "data/agent_io/phase456"
POLICIES = ("tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire")


def nums(entries):
    s = " ".join(str(e.get("value", "")) for e in entries).replace(",", "")
    return sorted(set(re.findall(r"\d+(?:\.\d+)?", s)))


def stated(entries):
    return any(e.get("status") != "not_stated" for e in entries)


def show(entries, key):
    return " | ".join(str(e.get(key, "")).replace("\n", " ") for e in entries)[:400]


picked = json.load(open(IO / "params_blind_picked.json"))
rows, summary = [], {}
for p in POLICIES:
    main = json.load(open(ROOT / "data/params" / f"{p}.json"))["fields"]
    blind = {}
    for f in (IO / "params_blind").glob(f"{p}__*.out.json"):
        blind.update(json.load(open(f)))
    n = ok = 0; missing = []
    for fld in picked[p]:
        if fld not in blind:
            missing.append(fld); continue
        a, b = main[fld]["entries"], blind[fld].get("entries") or []
        same = stated(a) == stated(b) and (nums(a) == nums(b) if stated(a) else True)
        n += 1; ok += same
        if not same:
            rows.append([p, fld, show(a, "value"), show(b, "value"), show(a, "quote"), show(b, "quote")])
    summary[p] = {"agree": ok, "compared": n, "sampled": len(picked[p]), "missing_blind_output": missing}
    print(f"{p}: {ok}/{n} agree ({len(picked[p])} sampled, missing {missing})")
tot_ok = sum(v["agree"] for v in summary.values()); tot_n = sum(v["compared"] for v in summary.values())
print(f"TOTAL {tot_ok}/{tot_n}")
with open(ROOT / "eval/phase456/params_disagreements.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["policy", "field", "value_A_main", "value_B_blind", "quote_A_main", "quote_B_blind"]); w.writerows(rows)
json.dump(summary, open(ROOT / "eval/phase456/params_agreement.json", "w"), indent=1)
