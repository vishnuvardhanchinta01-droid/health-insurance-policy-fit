"""Adversarial cases (eval/phase8/adversarial_cases.csv, built by scripts/phase8/adversarial_verifier.py, no LLM): 40 injected errors (drop a 'not', change a number,
opposite word, sentence from another policy) and 10 unmodified controls taken from cached correct answers. The current Verifier must refuse all 40 and pass all 10 controls.
Run: PYTHONPATH=scripts .venv/bin/python -m pytest tests/verify -q"""
import csv, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "verify"))
from verifier import check_answer

CHUNKS = {}
for p in ("tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire"):
    for l in open(ROOT / f"data/parsed/chunks/{p}.jsonl", encoding="utf-8"):
        c = json.loads(l); CHUNKS[c["chunk_id"]] = c["text"].strip()
CASES = list(csv.DictReader(open(ROOT / "eval/phase8/adversarial_cases.csv", encoding="utf-8")))


def run(c):
    texts = {i: CHUNKS[i] for i in c["retrieved_ids"].split(";") if i in CHUNKS}
    return check_answer(c["answer"], texts)


def test_case_counts():
    assert sum(c["kind"] != "control" for c in CASES) == 40 and sum(c["kind"] == "control" for c in CASES) == 10


def test_every_injected_error_is_refused():
    missed = [(c["kind"], c["injected"][:70]) for c in CASES if c["kind"] != "control" and run(c)["ok"]]
    assert not missed, missed


def test_unmodified_controls_pass():
    bad = [c["original"][:70] for c in CASES if c["kind"] == "control" and not run(c)["ok"]]
    assert not bad, bad
