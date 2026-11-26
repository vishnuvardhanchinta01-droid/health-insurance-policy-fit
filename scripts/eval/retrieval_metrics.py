#!/usr/bin/env python3
"""Standard retrieval metrics on the answerable final questions (59). No LLM calls, no API key.

  PYTHONPATH=scripts .venv/bin/python scripts/eval/retrieval_metrics.py             # every system (needs the embedding model)
  PYTHONPATH=scripts .venv/bin/python scripts/eval/retrieval_metrics.py --bm25-only  # keyword search and the stored final system only

Gold = the question's support_ids reduced to their parent chunks (a ~n piece suffix is dropped on both sides, so a piece and its parent count as the same chunk); written by the question writer, NOT owner-verified.
Every system is cut to its top 5 parent chunks, the same list length the answerer receives, so the rows are comparable.
  Hit@k     share of questions with at least one gold chunk in the top k
  Recall@k  mean over questions of (gold chunks in the top k) / (gold chunks)
  MRR@5     mean reciprocal rank of the first gold chunk in the top 5 (0 if none)
  nDCG@5    binary relevance, gold chunks relevant
Systems that call the search code live: random chunks from the right policy (mean of 200 draws, seed 42), BM25, embeddings,
hybrid (rank fusion), and hybrid with chunk titles and cross-reference expansion (the frozen retrieval configuration).
The final system's top 5 are read from eval/phase7/ladder_runs.jsonl (HyDE query, frozen retrieval, as sent to the answerer).
Writes eval/retrieval_final_metrics.csv.
"""
import argparse
import csv
import json
import math
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "retrieval"))
sys.path.insert(0, str(ROOT / "scripts" / "eval"))

K = 5
OUT = ROOT / "eval/retrieval_final_metrics.csv"
LIVE = [("Random chunks of the right policy (floor)", None),
        ("Keyword search (BM25)", "bm25|plain|noexp|parent"),
        ("Embedding search (bge-small)", "dense|plain|noexp|parent"),
        ("Hybrid: BM25 + embeddings, rank fusion", "hybrid|plain|noexp|parent"),
        ("Hybrid + chunk titles + cross-references (frozen)", "hybrid|prefix|expand|parent")]
STORED = [("Final system: HyDE query + frozen retrieval", "R1")]


def full(pol, i):
    """Full parent-chunk id. A trailing ~n (an item or piece of a chunk) is dropped: the search returns PARENT chunk ids, so a gold id such as
    4.Excl02~1 could never match and every system's score was understated (found 2026-11-20)."""
    return re.sub(r"~\d+$", "", i if ":" in i else f"{pol}:wording:{i}")


def parent_ids(ids):
    out = []
    for i in ids:
        i = re.sub(r"~\d+$", "", i)
        if i not in out:
            out.append(i)
    return out


def score(ranked, gold):
    r = parent_ids(ranked)[:K]      # both sides on parent ids: a ~n piece suffix is dropped and duplicates merged before the cut to 5
    g = set(gold)
    row = {}
    for k in (1, 3, 5):
        found = len(set(r[:k]) & g)
        row[f"hit{k}"] = float(found > 0)
        row[f"recall{k}"] = found / len(g)
    row["mrr5"] = next((1.0 / (i + 1) for i, c in enumerate(r) if c in g), 0.0)
    dcg = sum(1.0 / math.log2(i + 2) for i, c in enumerate(r) if c in g)
    idcg = sum(1.0 / math.log2(i + 2) for i in range(min(len(g), K)))
    row["ndcg5"] = dcg / idcg
    return row


def mean(rows):
    return {k: round(sum(r[k] for r in rows) / len(rows), 3) for k in rows[0]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bm25-only", action="store_true")
    a = ap.parse_args()
    qs = [q for q in csv.DictReader(open(ROOT / "eval/questions_v2_final.csv")) if q["type"] == "answerable"]
    gold = {q["qid"]: [full(q["policy_id"], s) for s in q["support_ids"].split(";") if s] for q in qs}
    from score_phase2 import Config, Searcher
    searcher = Searcher(dense=not a.bm25_only)
    pool = {}
    for p in searcher.passages:
        pool.setdefault(p["policy_id"], [])
        if p["parent_chunk_id"] not in pool[p["policy_id"]]:
            pool[p["policy_id"]].append(p["parent_chunk_id"])
    rows = []
    for name, cfg_name in LIVE:
        if cfg_name is None:
            rng = random.Random(42)
            per = []
            for q in qs:
                draws = [score(rng.sample(pool[q["policy_id"]], K), gold[q["qid"]]) for _ in range(200)]
                per.append(mean(draws))
        else:
            if a.bm25_only and not cfg_name.startswith("bm25"):
                continue
            r, p, e, par = cfg_name.split("|")
            cfg = Config(r, p == "prefix", e == "expand", par == "parent")
            per = [score(searcher.search(q["question"], q["policy_id"], cfg, k=10), gold[q["qid"]]) for q in qs]
        rows.append(dict(system=name, n=len(per), **mean(per)))
    runs = [json.loads(l) for l in open(ROOT / "eval/phase7/ladder_runs.jsonl", encoding="utf-8")]
    for name, rung in STORED:
        by = {r["qid"]: parent_ids(r["retrieved_ids"].split(";")) for r in runs if r["rung"] == rung}
        per = [score(by[q["qid"]], gold[q["qid"]]) for q in qs]
        rows.append(dict(system=name, n=len(per), **mean(per)))
    fields = ["system", "n", "hit1", "hit3", "hit5", "recall1", "recall3", "recall5", "mrr5", "ndcg5"]
    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r)
    print("wrote", OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
