#!/usr/bin/env python3
"""Round 2: judge v2 (sees the retrieved passages too).
  prepare --run NAME --answers CSV [--questions CSV --nbs JSONL --extra-items JSON]   writes data/agent_io/round2/<NAME>_j2/jbatch_NN.json (12 items max)
  collect --run NAME [--out CSV]                      reads jout_NN.json, appends rows to eval/round2/judgements_r2.csv (replaces rows of the same run label)
  report  --run NAME [--run ...]                      counts per verdict, unsupported_addition, per policy (Tata alone)
  calib-score --run NAME                              agreement of a calibration run with the gold labels in its map
"""
import argparse
import csv
import json
import random
import sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from r2common import *

OUT = R2 / "judgements_r2.csv"
COLS = ["run", "jid", "qid", "policy_id", "difficulty", "type", "verdict", "unsupported_addition", "extra_but_supported", "reason", "answer_run"]
PER = 12


def prepare(run, answers_csv, qpath, npath, label):
    ch, qs, nbs = chunks(), questions(qpath), neighbourhoods(npath)
    rows = [r for r in csv.DictReader(open(ROOT / answers_csv, encoding="utf-8")) if r["run"] == label]
    random.Random(11).shuffle(rows)
    d = IO / f"{run}_j2"
    d.mkdir(parents=True, exist_ok=True)
    instr = (ROOT / "scripts/round2/judge_v2.md").read_text()
    mapping = {}
    for b in range(0, len(rows), PER):
        n = b // PER + 1
        items = {}
        for j, a in enumerate(rows[b:b + PER], 1):
            q = qs[a["qid"]]
            jid = f"J{n:02d}-{j:02d}"
            exp = q["expected_answer"] if q["type"] == "answerable" else "not stated in the documents"
            nbt = nb_text(nbs[q["neighbourhood_id"]]) if q["neighbourhood_id"] in nbs else "(no neighbourhood: see expected answer)"
            items[jid] = dict(question=q["question"], expected_answer=exp, neighbourhood=nbt,
                              retrieved="\n\n".join(f"[{c}] {t}" for _, c, t in passages(a, ch)) if a["retrieved_ids"] else "(none)", system_answer=a["answer"])
            mapping[jid] = dict(qid=a["qid"], batch=n)
        json.dump(dict(instructions=instr, items=items), open(d / f"jbatch_{n:02d}.json", "w"), indent=1, ensure_ascii=False)
    json.dump(dict(map=mapping, answers=answers_csv, label=label, questions=qpath), open(d / "jmap.json", "w"), indent=1)
    print(f"{run}: {len(rows)} judge items in {len(range(0, len(rows), PER))} batches")


def collect(run, out):
    d = IO / f"{run}_j2"
    m = json.load(open(d / "jmap.json"))
    qs = questions(m["questions"])
    rows = []
    for jid, x in m["map"].items():
        p = d / f"jout_{x['batch']:02d}.json"
        v = json.load(open(p)).get(jid) if p.exists() else None
        if not v:
            continue
        q = qs[x["qid"]]
        rows.append(dict(run=run, jid=jid, qid=x["qid"], policy_id=q["policy_id"], difficulty=q.get("difficulty", ""), type=q["type"], verdict=v["verdict"],
                         unsupported_addition=bool(v["unsupported_addition"]), extra_but_supported=" | ".join(v.get("extra_but_supported") or []), reason=v["reason"], answer_run=m["label"]))
    old = list(csv.DictReader(open(out))) if Path(out).exists() else []
    old = [r for r in old if r["run"] != run]
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(old + rows)
    print(f"{run}: {len(rows)} of {len(m['map'])} collected")


def table(rs):
    c = Counter(r["verdict"] for r in rs)
    return " ".join(f"{v}={c[v]}" for v in VERDICTS) + f" unsupported={sum(str(r['unsupported_addition']) == 'True' for r in rs)}"


def report(runs, path=OUT):
    rows = list(csv.DictReader(open(path)))
    for run in runs:
        rs = [r for r in rows if r["run"] == run]
        print(f"\n== {run} (judge v2) n={len(rs)}\n  all  {table(rs)}")
        for p in POLICIES:
            print(f"  {p[:8]:8}{' (OCR)' if p.startswith('tata') else '      '} n={sum(r['policy_id'] == p for r in rs):2} {table([r for r in rs if r['policy_id'] == p])}")
        for dname in sorted({r['difficulty'] for r in rs if r['difficulty']}):
            print(f"  diff {dname:12} {table([r for r in rs if r['difficulty'] == dname])}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd")
    ap.add_argument("--run", action="append")
    ap.add_argument("--answers", default="eval/round2/answers_r2.csv")
    ap.add_argument("--label")
    ap.add_argument("--questions", default="eval/questions_v2.csv")
    ap.add_argument("--nbs", default="eval/neighbourhoods_v2.jsonl")
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    if a.cmd == "prepare":
        prepare(a.run[0], a.answers, a.questions, a.nbs, a.label or a.run[0])
    elif a.cmd == "collect":
        collect(a.run[0], a.out)
    elif a.cmd == "report":
        report(a.run, a.out)
