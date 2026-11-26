"""Round 2 helpers: load questions, neighbourhoods, chunks and the answers of any run (old answers csv or a Round 2 answers csv)."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
POLICIES = ("tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire")
R2 = ROOT / "eval/round2"
IO = ROOT / "data/agent_io/round2"
VERDICTS = ["correct", "partly_correct", "wrong", "rightly_abstained", "wrongly_abstained"]


def chunks():
    ch = {}
    for p in POLICIES:
        for line in open(ROOT / "data/parsed/chunks" / f"{p}.jsonl", encoding="utf-8"):
            c = json.loads(line)
            ch[c["chunk_id"]] = c
    return ch


def questions(path="eval/questions_v2.csv"):
    return {q["qid"]: q for q in csv.DictReader(open(ROOT / path, encoding="utf-8"))}


def neighbourhoods(path="eval/neighbourhoods_v2.jsonl"):
    return {n["neighbourhood_id"]: n for n in (json.loads(l) for l in open(ROOT / path, encoding="utf-8"))}


def nb_text(nb):
    return "\n\n".join(f"[{c['id']}] {c['text'].strip()}" for c in nb["chunks"])


def answers(run, path="eval/answers_v2_agents.csv"):
    """{qid: row} for one run."""
    return {r["qid"]: r for r in csv.DictReader(open(ROOT / path, encoding="utf-8")) if r["run"] == run}


def passages(row, ch):
    """The retrieved passages of an answer row as [(label, chunk_id, text)] in rank order (P1..)."""
    ids = [c for c in row["retrieved_ids"].split(";") if c]
    return [(f"P{k}", c, ch[c]["text"].strip()) for k, c in enumerate(ids, 1)]
