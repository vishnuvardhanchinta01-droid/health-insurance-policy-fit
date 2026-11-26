import csv, json, sys
from collections import Counter
sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from r2common import *
qs = questions(); m = json.load(open(IO / "err/emap.json")); rows = []
for iid, x in m.items():
    v = json.load(open(IO / f"err/eout_{x['batch']:02d}.json"))[iid]
    rows.append(dict(qid=x["qid"], policy=qs[x["qid"]]["policy_id"], verdict=x["old_verdict"], **{"class": v["class"]}, reason=v["reason"], passage_ids=";".join(v.get("passage_ids", [])), question=qs[x["qid"]]["question"]))
with open(R2 / "error_analysis_tune.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print(Counter(r["class"] for r in rows)); print(Counter((r["policy"][:8], r["class"]) for r in rows))
for r in rows: print(r["qid"], r["verdict"], r["class"], "|", r["reason"][:110])
