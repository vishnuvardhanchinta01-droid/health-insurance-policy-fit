#!/usr/bin/env python3
"""v2 Step 5: answer step. Backends:  stub | agents | anthropic | gemini   (anthropic and gemini are stubs: they would read a key from the environment
only, never print or log it, and are NOT run now).

  prepare  --run NAME --split tune|held_out --system D|C|A   writes data/agent_io/<NAME>/batch_NN.json (10 questions each) and the batch map
             D = frozen config (hybrid|prefix|expand|parent), top-5 parent chunks, policy-filtered
             C = naive RAG: bm25|plain|noexp|parent, top-5
             A = no passages at all
           A batch holds ONLY an opaque id, the question and the passages (no type, no neighbourhood, no expected answer, no ranks).
  collect  --run NAME   reads data/agent_io/<NAME>/answers_NN.json and appends rows to eval/answers_v2_agents.csv
  stub     --run NAME   (backend stub) writes extractive placeholder answers so the pipeline can be tested without any agent
Agent runs are not bit-reproducible: everything the agents wrote stays in data/agent_io/<NAME>/ and eval/answers_v2_agents.csv.
"""
import argparse
import csv
import hashlib
import json
import os
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "retrieval"))
BATCH = 10
FROZEN = "hybrid|prefix|expand|parent"
SYSTEMS = {"D": FROZEN, "C": "bm25|plain|noexp|parent", "A": None}
OUT = ROOT / "eval/answers_v2_agents.csv"
COLS = ["run", "split", "system", "batch", "opaque_id", "qid", "question", "answer", "cites", "cited_chunk_ids", "retrieved_ids", "abstained", "prompt_sha256"]
ABSTAIN = ("not stated in the documents", "i cannot tell without the policy document")


def prompt_path(system):
    return ROOT / "scripts/answer" / ("ANSWER_PROMPT_A.md" if system == "A" else "ANSWER_PROMPT.md")


def prompt_hash(system):
    return hashlib.sha256(prompt_path(system).read_bytes()).hexdigest()


def load_chunks():
    ch = {}
    for pol in ("tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire"):
        for line in open(ROOT / "data/parsed/chunks" / f"{pol}.jsonl"):
            c = json.loads(line)
            ch[c["chunk_id"]] = c
    return ch


def prepare(run, split, system):
    from search import Config, Searcher
    from score_phase2 import ALL_CONFIGS
    qs = [q for q in csv.DictReader(open(ROOT / "eval/questions_v2.csv")) if q["split"] == split]
    chunks = load_chunks()
    cfg = next((c for c in ALL_CONFIGS if c.name == SYSTEMS[system]), None)
    searcher = Searcher(dense=bool(cfg and cfg.retriever != "bm25")) if cfg else None
    rng = random.Random(42)
    order = list(range(len(qs)))
    rng.shuffle(order)                     # batch order is mixed, so answerable and not-stated questions are not grouped
    d = ROOT / "data/agent_io" / run
    d.mkdir(parents=True, exist_ok=True)
    mapping = {}
    for b in range(0, len(order), BATCH):
        n = b // BATCH + 1
        items = {}
        for j, qi in enumerate(order[b:b + BATCH], 1):
            q = qs[qi]
            oid = f"B{n:02d}-{j:02d}"
            ranked = searcher.search(q["question"], q["policy_id"], cfg, k=5) if cfg else []
            items[oid] = {"question": q["question"], "passages": [{"label": f"P{k}", "text": chunks[c]["text"].strip()} for k, c in enumerate(ranked, 1)]}
            mapping[oid] = dict(qid=q["qid"], retrieved=ranked, batch=n)
        json.dump(dict(instructions=prompt_path(system).read_text(), items=items), open(d / f"batch_{n:02d}.json", "w"), indent=1, ensure_ascii=False)
    json.dump(mapping, open(d / "map.json", "w"), indent=1)
    json.dump(dict(run=run, split=split, system=system, config=SYSTEMS[system], prompt_sha256=prompt_hash(system)), open(d / "run.json", "w"), indent=1)
    print(f"{run}: {len(qs)} questions in {len(range(0, len(order), BATCH))} batches, system {system}, prompt sha256 {prompt_hash(system)[:12]}")


def collect(run):
    d = ROOT / "data/agent_io" / run
    meta, mapping = json.load(open(d / "run.json")), json.load(open(d / "map.json"))
    qs = {q["qid"]: q for q in csv.DictReader(open(ROOT / "eval/questions_v2.csv"))}
    rows = []
    for oid, m in mapping.items():
        n = m["batch"]
        p = d / f"answers_{n:02d}.json"
        if not p.exists():
            continue
        ans = json.load(open(p)).get(oid)
        if ans is None:
            continue
        text = ans["answer"].strip()
        cites = ans.get("cites", [])
        cited = [m["retrieved"][int(c[1:]) - 1] for c in cites if c[1:].isdigit() and 0 < int(c[1:]) <= len(m["retrieved"])]
        rows.append(dict(run=run, split=meta["split"], system=meta["system"], batch=n, opaque_id=oid, qid=m["qid"], question=qs[m["qid"]]["question"], answer=text, cites=";".join(cites),
                         cited_chunk_ids=";".join(cited), retrieved_ids=";".join(m["retrieved"]), abstained=any(a in text.lower() for a in ABSTAIN) and not cites or text.lower().startswith(ABSTAIN),
                         prompt_sha256=meta["prompt_sha256"]))
    old = [r for r in csv.DictReader(open(OUT))] if OUT.exists() else []
    old = [r for r in old if r["run"] != run]
    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(old + rows)
    print(f"{run}: {len(rows)} of {len(mapping)} answers collected")


def stub(run):
    """Backend stub: extractive placeholder (first 200 characters of the top passage), only to test the pipeline."""
    d = ROOT / "data/agent_io" / run
    for p in sorted(d.glob("batch_*.json")):
        b = json.load(open(p))
        out = {oid: {"answer": (it["passages"][0]["text"][:200] + " [P1]") if it["passages"] else "not stated in the documents", "cites": ["P1"] if it["passages"] else []}
               for oid, it in b["items"].items()}
        json.dump(out, open(d / p.name.replace("batch_", "answers_"), "w"), indent=1)
    print("stub answers written")


def external_stub(name):
    key = os.environ.get({"anthropic": "ANTHROPIC_API_KEY", "gemini": "GEMINI_API_KEY"}[name])
    raise SystemExit(f"backend {name!r} is a stub: not implemented and never run in this project phase (the key, if any, is read from the environment and is never printed or logged)."
                     + ("" if key else " No key is set."))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["prepare", "collect", "stub"])
    ap.add_argument("--run", required=True)
    ap.add_argument("--split", choices=["tune", "held_out"])
    ap.add_argument("--system", choices=list(SYSTEMS))
    ap.add_argument("--backend", default="agents", choices=["stub", "agents", "anthropic", "gemini"])
    a = ap.parse_args()
    if a.backend in ("anthropic", "gemini"):
        external_stub(a.backend)
    if a.cmd == "prepare":
        prepare(a.run, a.split, a.system)
    elif a.cmd == "collect":
        collect(a.run)
    else:
        stub(a.run)


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "scripts" / "eval"))
    main()
