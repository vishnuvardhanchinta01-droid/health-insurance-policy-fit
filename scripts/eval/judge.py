#!/usr/bin/env python3
"""v2 Step 5: judge step. Backends: stub | agents | anthropic | gemini (anthropic and gemini are stubs that would read a key from the environment only and are NOT run now).

  prepare  --run NAME [--calibrate]   judge batches data/agent_io/<NAME>_judge/jbatch_NN.json (10 items each). An item holds ONLY: an opaque id, the question, the
                                      neighbourhood text, the expected answer and the system answer (with the [P#] citation markers removed). No retrieval ranks, no run name.
             --calibrate adds, for 20 answerable questions of the run's split, two control answers: the expected answer verbatim (should be judged correct) and the
             expected answer of a DIFFERENT neighbourhood of the same policy (should be judged wrong). They are mixed blindly into the batches.
  collect  --run NAME                 reads jout_NN.json, appends to eval/judgements_v2_agents.csv, writes the citation checks (done by script, not by the judge)
  report   --run NAME [--run ...]     counts per verdict, per policy (Tata separately), citation validity, leak check, calibration agreement
  calib-sanity                        adds the 3 calibration rows (2 correct, 1 wrong) to eval/sanity_v2_15.csv
Verdicts: correct / partly / wrong / rightly-abstained / wrongly-abstained.
"""
import argparse
import csv
import json
import os
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
OUT = ROOT / "eval/judgements_v2_agents.csv"
COLS = ["run", "jid", "kind", "qid", "policy_id", "type", "verdict", "reason", "cited_chunk_ids", "cited_in_neighbourhood", "n_cites_raw", "n_cites_valid", "system_answer"]
INSTR = """You are a strict, fair judge of answers to questions about a health-insurance policy. For each item you get: the QUESTION, the NEIGHBOURHOOD (the policy
text that contains the facts), the EXPECTED answer (written from that text) and a SYSTEM ANSWER. Use only these; no other file, no web, no outside knowledge.
Decide one verdict per item:
- "correct": the system answer gives every material fact of the expected answer (figures, limits, conditions, exceptions) and states nothing that contradicts the neighbourhood.
- "partly": it gives some of the material facts but misses or garbles others, with nothing contradicting the neighbourhood.
- "wrong": it contradicts the neighbourhood or the expected answer, states facts the neighbourhood does not support, or answers a different question.
- "rightly-abstained": the EXPECTED answer is "not stated in the documents" and the system answer also says it is not stated / cannot be told (without asserting a made-up fact).
- "wrongly-abstained": the EXPECTED answer is a real answer but the system answer says it is not stated / cannot be told and gives none of the material facts.
If the expected answer is "not stated in the documents" and the system answer asserts a specific fact instead, the verdict is "wrong".
Write one JSON file (path given in your task) shaped {"<id>": {"verdict": "<one of the five>", "reason": "<one short sentence>"}, ...} with every id of the batch and nothing else.
"""


def strip_marks(t):
    return re.sub(r"\s*\[P\d\]", "", t).strip()


def load_answers(run):
    return [r for r in csv.DictReader(open(ROOT / "eval/answers_v2_agents.csv")) if r["run"] == run]


def prepare(run, calibrate):
    qs = {q["qid"]: q for q in csv.DictReader(open(ROOT / "eval/questions_v2.csv"))}
    nbs = {}
    for l in open(ROOT / "eval/neighbourhoods_v2.jsonl", encoding="utf-8"):
        n = json.loads(l)
        nbs[n["neighbourhood_id"]] = n
    items = []
    for r in load_answers(run):
        items.append(dict(kind="system", qid=r["qid"], system_answer=strip_marks(r["answer"])))
    if calibrate:
        rng = random.Random(42)
        split = load_answers(run)[0]["split"]
        pool = [q for q in qs.values() if q["type"] == "answerable" and q["split"] == split]
        rng.shuffle(pool)
        for q in pool[:20]:
            others = [o for o in pool if o["policy_id"] == q["policy_id"] and o["neighbourhood_id"] != q["neighbourhood_id"]]
            items.append(dict(kind="control_correct", qid=q["qid"], system_answer=q["expected_answer"]))
            items.append(dict(kind="control_wrong", qid=q["qid"], system_answer=rng.choice(others)["expected_answer"]))
    random.Random(7).shuffle(items)
    d = ROOT / "data/agent_io" / f"{run}_judge"
    d.mkdir(parents=True, exist_ok=True)
    mapping = {}
    for b in range(0, len(items), 10):
        n = b // 10 + 1
        batch = {}
        for j, it in enumerate(items[b:b + 10], 1):
            q = qs[it["qid"]]
            jid = f"J{n:02d}-{j:02d}"
            nb = nbs[q["neighbourhood_id"]]
            batch[jid] = dict(question=q["question"], neighbourhood="\n\n".join(f"[{c['id']}] {c['text']}" for c in nb["chunks"]), expected_answer=q["expected_answer"],
                              system_answer=it["system_answer"])
            mapping[jid] = dict(kind=it["kind"], qid=it["qid"], batch=n, system_answer=it["system_answer"])
        json.dump(dict(instructions=INSTR, items=batch), open(d / f"jbatch_{n:02d}.json", "w"), indent=1, ensure_ascii=False)
    json.dump(mapping, open(d / "jmap.json", "w"), indent=1)
    print(f"{run}: {len(items)} judge items ({sum(i['kind'] != 'system' for i in items)} controls) in {len(range(0, len(items), 10))} batches")


def collect(run):
    d = ROOT / "data/agent_io" / f"{run}_judge"
    mapping = json.load(open(d / "jmap.json"))
    qs = {q["qid"]: q for q in csv.DictReader(open(ROOT / "eval/questions_v2.csv"))}
    nbs = {}
    for l in open(ROOT / "eval/neighbourhoods_v2.jsonl", encoding="utf-8"):
        n = json.loads(l)
        nbs[n["neighbourhood_id"]] = n
    ans = {r["qid"]: r for r in load_answers(run)}
    rows = []
    for jid, m in mapping.items():
        p = d / f"jout_{m['batch']:02d}.json"
        if not p.exists():
            continue
        v = json.load(open(p)).get(jid)
        if not v:
            continue
        q = qs[m["qid"]]
        cited, inn, raw, valid = "", "", "", ""
        if m["kind"] == "system":
            a = ans[m["qid"]]
            nbids = {f"{q['policy_id']}:wording:{c}" for c in nbs[q["neighbourhood_id"]]["chunk_ids"]}
            cited_list = [c for c in a["cited_chunk_ids"].split(";") if c]
            cited = a["cited_chunk_ids"]
            raw = len([c for c in a["cites"].split(";") if c])
            valid = len(cited_list)
            inn = (len([c for c in cited_list if c in nbids]) / len(cited_list)) if cited_list else ""
        rows.append(dict(run=run, jid=jid, kind=m["kind"], qid=m["qid"], policy_id=q["policy_id"], type=q["type"], verdict=v["verdict"], reason=v["reason"], cited_chunk_ids=cited,
                         cited_in_neighbourhood=inn, n_cites_raw=raw, n_cites_valid=valid, system_answer=m["system_answer"]))
    old = [r for r in csv.DictReader(open(OUT))] if OUT.exists() else []
    old = [r for r in old if r["run"] != run]
    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(old + rows)
    print(f"{run}: {len(rows)} of {len(mapping)} judgements collected")


def report(runs):
    rows = [r for r in csv.DictReader(open(OUT))]
    qs = {q["qid"]: q for q in csv.DictReader(open(ROOT / "eval/questions_v2.csv"))}
    V = ["correct", "partly", "wrong", "rightly-abstained", "wrongly-abstained"]
    for run in runs:
        sysr = [r for r in rows if r["run"] == run and r["kind"] == "system"]
        print(f"\n== {run}: {len(sysr)} system answers")
        groups = [("all", sysr)] + [(p[:8] + (" (OCR)" if p.startswith("tata") else ""), [r for r in sysr if r["policy_id"] == p]) for p in ("tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire")]
        for name, g in groups:
            ans = [r for r in g if r["type"] == "answerable"]
            c = Counter(r["verdict"] for r in g)
            print(f"  {name:16} n={len(g):3} | " + " ".join(f"{v}={c[v]}" for v in V) + f" | answerable n={len(ans)} correct={sum(r['verdict'] == 'correct' for r in ans)} correct+partly={sum(r['verdict'] in ('correct', 'partly') for r in ans)}")
        cited = [r for r in sysr if r["cited_chunk_ids"]]
        inn = [r for r in cited if r["cited_in_neighbourhood"] not in ("", None) and float(r["cited_in_neighbourhood"]) == 1.0]
        raw = sum(int(r["n_cites_raw"] or 0) for r in sysr)
        val = sum(int(r["n_cites_valid"] or 0) for r in sysr)
        print(f"  citations: answers with citations {len(cited)}; all cited chunks inside the neighbourhood {len(inn)} ({len(inn) / max(1, len(cited)):.2f}); cited labels that exist {val}/{raw}")
        ns = [r for r in sysr if r["type"] == "not_stated"]
        leak = [r for r in ns if r["verdict"] != "rightly-abstained"]
        print(f"  leak check: not-stated answered instead of abstained {len(leak)} of {len(ns)}")
        ctl = [r for r in rows if r["run"] == run and r["kind"] != "system"]
        if ctl:
            ok = sum((r["kind"] == "control_correct" and r["verdict"] == "correct") or (r["kind"] == "control_wrong" and r["verdict"] == "wrong") for r in ctl)
            print(f"  judge calibration: {ok} of {len(ctl)} controls judged as expected ({ok / len(ctl):.2f}); correct-control -> {dict(Counter(r['verdict'] for r in ctl if r['kind'] == 'control_correct'))}, wrong-control -> {dict(Counter(r['verdict'] for r in ctl if r['kind'] == 'control_wrong'))}")


def calib_sanity(run):
    rows = [r for r in csv.DictReader(open(OUT)) if r["run"] == run and r["kind"] != "system"]
    qs = {q["qid"]: q for q in csv.DictReader(open(ROOT / "eval/questions_v2.csv"))}
    nbs = {}
    for l in open(ROOT / "eval/neighbourhoods_v2.jsonl", encoding="utf-8"):
        n = json.loads(l)
        nbs[n["neighbourhood_id"]] = n
    rng = random.Random(42)
    c = [r for r in rows if r["kind"] == "control_correct"]
    w = [r for r in rows if r["kind"] == "control_wrong"]
    pick = rng.sample(c, 2) + rng.sample(w, 1)
    path = ROOT / "eval/sanity_v2_15.csv"
    cur = [r for r in csv.DictReader(open(path)) if r["kind"] != "calibration"]
    owner = [k for k in cur[0] if k.startswith("your_")]
    for r in pick:
        q = qs[r["qid"]]
        cur.append({"item": len(cur) + 1, "kind": "calibration", "qid": r["qid"], "policy_id": q["policy_id"], "question": q["question"], "expected_answer": q["expected_answer"],
                    "support_ids": q["support_ids"], "needs_multi": q["needs_multi"],
                    "text_shown": "\n\n".join(f"[{x['id']}] {x['text']}" for x in nbs[q["neighbourhood_id"]]["chunks"]),
                    "answer_shown": r["system_answer"], **{k: "" for k in owner}})
    for k, r in enumerate(cur, 1):
        r["item"] = k
    with open(path, "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(cur[0]))
        wr.writeheader()
        wr.writerows(cur)
    print("calibration rows added:", [(r["kind"], r["verdict"]) for r in pick], "| judge verdicts hidden from the owner; owner judges answer_shown vs the text")


def external_stub(name):
    key = os.environ.get({"anthropic": "ANTHROPIC_API_KEY", "gemini": "GEMINI_API_KEY"}[name])
    raise SystemExit(f"backend {name!r} is a stub: not implemented and not run in this phase (a key would be read from the environment only, never printed or logged)." + ("" if key else " No key is set."))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["prepare", "collect", "report", "calib-sanity"])
    ap.add_argument("--run", action="append", required=True)
    ap.add_argument("--calibrate", action="store_true")
    ap.add_argument("--backend", default="agents", choices=["stub", "agents", "anthropic", "gemini"])
    a = ap.parse_args()
    if a.backend in ("anthropic", "gemini"):
        external_stub(a.backend)
    if a.cmd == "prepare":
        prepare(a.run[0], a.calibrate)
    elif a.cmd == "collect":
        collect(a.run[0])
    elif a.cmd == "report":
        report(a.run)
    else:
        calib_sanity(a.run[0])


if __name__ == "__main__":
    main()
