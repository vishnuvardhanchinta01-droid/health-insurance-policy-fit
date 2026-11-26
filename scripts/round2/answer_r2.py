#!/usr/bin/env python3
"""Round 2 answer step (agents backend only; no API). Passages are labelled with their chunk ids.
  prepare --run NAME --split tune|held_out|final --system D|C|A [--retrieval CFGNAME|rerank:CFGNAME] [--prompt PATH] [--questions CSV]
  collect --run NAME      -> appends to eval/round2/answers_r2.csv (same columns as the v2 answers csv)
D = hybrid|prefix|expand|parent top-5 (or the --retrieval config), C = bm25|plain|noexp|parent top-5, A = no passages.
"""
import argparse, csv, hashlib, json, random, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).parent.parent / "retrieval")); sys.path.insert(0, str(Path(__file__).parent.parent / "eval"))
from r2common import *

BATCH = 12
OUT = R2 / "answers_r2.csv"
COLS = ["run", "split", "system", "batch", "opaque_id", "qid", "question", "answer", "cites", "cited_chunk_ids", "retrieved_ids", "abstained", "prompt_sha256"]
FROZEN_V1 = "hybrid|prefix|expand|parent"
SYS = {"D": FROZEN_V1, "C": "bm25|plain|noexp|parent", "A": None}


def retrieve(searcher, cfgname, q, k=5):
    from score_phase2 import ALL_CONFIGS
    cfg = next(c for c in ALL_CONFIGS if c.name == cfgname)
    return searcher.search(q["question"], q["policy_id"], cfg, k=k)


def prepare(run, split, system, retrieval, prompt, qpath, plabels=False):
    from search import Searcher
    ch = chunks()
    qs = [q for q in questions(qpath).values() if q["split"] == split]
    cfgname = retrieval or SYS[system]
    searcher = Searcher(dense=bool(cfgname and not cfgname.startswith("bm25"))) if cfgname else None
    instr = Path(prompt).read_text()
    order = list(range(len(qs))); random.Random(42).shuffle(order)
    d = IO / run; d.mkdir(parents=True, exist_ok=True)
    mapping = {}
    for b in range(0, len(order), BATCH):
        n = b // BATCH + 1; items = {}
        for j, qi in enumerate(order[b:b + BATCH], 1):
            q = qs[qi]; oid = f"B{n:02d}-{j:02d}"
            ranked = retrieve(searcher, cfgname, q) if cfgname else []
            items[oid] = dict(question=q["question"], passages=[({"label": f"P{k}", "text": ch[c]["text"].strip()} if plabels else {"id": c, "text": ch[c]["text"].strip()}) for k, c in enumerate(ranked, 1)])
            mapping[oid] = dict(qid=q["qid"], retrieved=ranked, batch=n)
        json.dump(dict(instructions=instr, items=items), open(d / f"batch_{n:02d}.json", "w"), indent=1, ensure_ascii=False)
    sha = hashlib.sha256(Path(prompt).read_bytes()).hexdigest()
    json.dump(mapping, open(d / "map.json", "w"), indent=1)
    json.dump(dict(run=run, split=split, system=system, config=cfgname, plabels=plabels, prompt=str(prompt), prompt_sha256=sha, questions=qpath), open(d / "run.json", "w"), indent=1)
    print(f"{run}: {len(qs)} questions, {len(range(0, len(order), BATCH))} batches, config {cfgname}, prompt sha {sha[:12]}")


def collect(run):
    d = IO / run; meta, mp = json.load(open(d / "run.json")), json.load(open(d / "map.json"))
    qs = questions(meta["questions"]); rows = []
    for oid, m in mp.items():
        p = d / f"answers_{m['batch']:02d}.json"
        a = (json.load(open(p)).get(oid) if p.exists() else None)
        if not a:
            continue
        text = a["answer"]
        if meta.get("plabels"):                  # old prompt: [P1]..[P5] labels, mapped back to chunk ids
            raw = re.findall(r"\[(P\d)\]", text)
            cited = [m["retrieved"][int(x[1:]) - 1] for x in dict.fromkeys(raw) if int(x[1:]) <= len(m["retrieved"])]
        else:
            raw = re.findall(r"\[([^\]\s]+:[^\]\s]+)\]", text)
            cited = [c for c in dict.fromkeys(raw) if c in m["retrieved"]]
        low = text.lower()
        abst = low.startswith("not stated") or "not stated in the provided policy text" in low and not cited
        rows.append(dict(run=run, split=meta["split"], system=meta["system"], batch=m["batch"], opaque_id=oid, qid=m["qid"], question=qs[m["qid"]]["question"], answer=text,
                         cites=";".join(raw), cited_chunk_ids=";".join(cited), retrieved_ids=";".join(m["retrieved"]), abstained=abst, prompt_sha256=meta["prompt_sha256"]))
    old = list(csv.DictReader(open(OUT))) if OUT.exists() else []
    old = [r for r in old if r["run"] != run]
    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS); w.writeheader(); w.writerows(old + rows)
    print(f"{run}: {len(rows)} of {len(mp)} answers collected")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd"); ap.add_argument("--run", required=True); ap.add_argument("--split", default="tune"); ap.add_argument("--system", default="D")
    ap.add_argument("--retrieval"); ap.add_argument("--plabels", action="store_true"); ap.add_argument("--prompt", default="scripts/round2/answer_prompt_v2.md"); ap.add_argument("--questions", default="eval/questions_v2.csv")
    a = ap.parse_args()
    if a.cmd == "prepare":
        prepare(a.run, a.split, a.system, a.retrieval, ROOT / a.prompt, a.questions, a.plabels)
    else:
        collect(a.run)
