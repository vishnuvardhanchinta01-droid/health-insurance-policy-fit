#!/usr/bin/env python3
"""Step 3: methods M1-M4 vs the frozen baseline on tune_indirect (n=26 rows) and the old tune set (n=51 answerable), 4 retrieval metrics.
  .venv/bin/python scripts/round3/run_r3.py --split tune [--max-calls N]       resumable (LLM calls are cached)
  .venv/bin/python scripts/round3/run_r3.py --split final                      final second look: 59 answerable final questions with the chosen method
Output: eval/round3/r3_methods.csv (tune) and eval/round3/r3_final.csv.
"""
import argparse, csv, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
for sub in ("retrieval", "llm", "eval", "round2"):
    sys.path.insert(0, str(ROOT / "scripts" / sub))
import client
from query_rewrite import run_method
from score_v2 import question_metrics, MET

METHODS = ["baseline", "m1", "m2", "m3", "m4"]
SHOW = ["section_hit5", "support_found5", "anchor_hit5", "coverage10"]


def nbs(path):
    return {n["neighbourhood_id"]: n for n in map(json.loads, open(ROOT / path, encoding="utf-8"))}


def evaluate(qs, nb, methods, label):
    rows = []
    for m in methods:
        ms = []
        for q in qs:
            ranked = run_method(m, q["question"], q["policy_id"], k=10)
            ms.append((q, question_metrics(ranked, nb[q["neighbourhood_id"]], q)))
        rows += slice_rows(label, m, ms)
    return rows


def slice_rows(label, method, items):
    out = []
    slices = [("all", lambda q: True), ("tata", lambda q: q["policy_id"] == "tata_medicare_plus"), ("non_tata", lambda q: q["policy_id"] != "tata_medicare_plus")]
    diffs = sorted({q.get("difficulty", "") for q, _ in items if q.get("difficulty")})
    slices += [(f"difficulty={d}", (lambda d: lambda q: q.get("difficulty") == d)(d)) for d in diffs]
    slices += [(p, (lambda p: lambda q: q["policy_id"] == p)(p)) for p in sorted({q["policy_id"] for q, _ in items})]
    for name, f in slices:
        sel = [m for q, m in items if f(q)]
        if sel:
            out.append(dict(set=label, method=method, slice=name, n=len(sel), **{k: round(sum(m[k] for m in sel) / len(sel), 3) for k in MET}))
    return out


def write(rows, path):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--split", required=True); ap.add_argument("--max-calls", type=int); ap.add_argument("--methods", default=",".join(METHODS))
    a = ap.parse_args()
    client.set_run(f"r3_{a.split}", a.max_calls)
    methods = a.methods.split(",")
    if a.split == "tune":
        ind = list(csv.DictReader(open(ROOT / "eval/round3/tune_indirect.csv", encoding="utf-8")))
        old = [q for q in csv.DictReader(open(ROOT / "eval/questions_v2.csv", encoding="utf-8")) if q["split"] == "tune" and q["type"] == "answerable"]
        nb = nbs("eval/neighbourhoods_v2.jsonl")
        rows = evaluate(ind, nb, methods, "tune_indirect") + evaluate(old, nb, methods, "old_tune")
        write(rows, ROOT / "eval/round3/r3_methods.csv")
        for r in rows:
            if r["slice"] == "all":
                print(r["set"], r["method"], r["n"], *[f"{k}={r[k]}" for k in SHOW])
    else:
        chosen = a.methods
        qs = [q for q in csv.DictReader(open(ROOT / "eval/questions_v2_final.csv", encoding="utf-8")) if q["type"] == "answerable"]
        rows = evaluate(qs, nbs("eval/neighbourhoods_v2_final.jsonl"), chosen.split(","), "final_second_look")
        write(rows, ROOT / "eval/round3/r3_final.csv")
        for r in rows:
            if r["slice"] in ("all", "tata", "difficulty=indirect", "difficulty=direct"):
                print(r["method"], r["slice"], r["n"], *[f"{k}={r[k]}" for k in SHOW])
