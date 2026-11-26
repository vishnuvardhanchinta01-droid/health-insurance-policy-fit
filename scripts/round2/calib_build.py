"""Round 2 step 2: turn calibration answers into an answers csv (label calib) with the tune_D retrieved passages, and score judge output against the gold labels."""
import csv, json, sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from r2common import *
d = IO / "calib"; gold = json.load(open(d / "gold.json")); qs = questions(); tune = answers("tune_D")
OUT = R2 / "answers_calib.csv"; COLS = ["run", "qid", "answer", "retrieved_ids"]
if sys.argv[1] == "build":
    out = json.load(open(d / "cout.json")); rows = []
    for iid, g in gold.items():
        a = g.get("answer") or out[iid]["answer"]
        rows.append(dict(run="calib", qid=iid, answer=a, retrieved_ids=tune[g["qid"]]["retrieved_ids"]))
    # the judge prep maps qid -> question: use a calibration questions file keyed by K-ids
    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS); w.writeheader(); w.writerows(rows)
    qrows = []
    for iid, g in gold.items():
        q = dict(qs[g["qid"]]); q["qid"] = iid; qrows.append(q)
    with open(R2 / "questions_calib.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(qrows[0])); w.writeheader(); w.writerows(qrows)
    print("built", len(rows))
else:
    j = {r["qid"]: r for r in csv.DictReader(open(R2 / "judgements_r2.csv")) if r["run"] == sys.argv[2]}
    ok = sum(j[i]["verdict"] == g["verdict"] for i, g in gold.items())
    inv = [i for i, g in gold.items() if g["unsupported"]]
    flagged = sum(j[i]["unsupported_addition"] == "True" for i in inv)
    falsepos = [i for i, g in gold.items() if not g["unsupported"] and j[i]["unsupported_addition"] == "True"]
    print(f"agreement {ok}/30; invented flagged {flagged}/{len(inv)}; false unsupported flags {len(falsepos)} {falsepos}")
    for i, g in gold.items():
        if j[i]["verdict"] != g["verdict"] or (g["unsupported"] and j[i]["unsupported_addition"] != "True"):
            print(" MISS", i, g["role"], "gold", g["verdict"], "got", j[i]["verdict"], j[i]["unsupported_addition"], "|", j[i]["reason"][:140])
