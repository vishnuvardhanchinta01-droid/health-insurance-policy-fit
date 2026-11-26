#!/usr/bin/env python3
"""Phase 2 tests: BM25 arithmetic, RRF, policy filter, parent vs passage mode, expansion, scoring metrics.
No question set is scored here. Run: .venv/bin/python tests/retrieval/test_phase2.py"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "retrieval"))
sys.path.insert(0, str(ROOT / "scripts" / "eval"))
from bm25 import BM25, tokenize  # noqa: E402
from search import Config, Searcher, rrf  # noqa: E402
from score_phase2 import gold_for, metrics  # noqa: E402


def test_bm25_hand_computed():
    docs = ["room rent limit", "room charges", "cataract limit"]
    bm = BM25(docs, k1=1.5, b=0.75)
    avg = (3 + 2 + 2) / 3
    idf = math.log(1 + (3 - 2 + 0.5) / (2 + 0.5))           # "limit" is in 2 of 3 documents
    want = idf * 1 * 2.5 / (1 + 1.5 * (1 - 0.75 + 0.75 * 3 / avg))
    assert abs(bm.scores("limit")[0] - want) < 1e-9
    assert bm.scores("zebra") == [0.0, 0.0, 0.0]
    assert tokenize("The room-rent of Rs. 5,000") == ["room", "rent", "rs", "5", "000"]


def test_rrf():
    out = dict(rrf([["a", "b", "c"], ["b", "a", "d"]], k=60))
    assert abs(out["a"] - (1 / 61 + 1 / 62)) < 1e-12 and abs(out["b"] - out["a"]) < 1e-12
    assert abs(out["d"] - 1 / 63) < 1e-12 and list(out)[-1] in ("c", "d")


def test_policy_filter_and_modes():
    s = Searcher(dense=False)
    for pol in s.by_policy:
        for cfg in (Config("bm25"), Config("bm25", True, True, False)):
            r = s.search("room rent sum insured waiting period", pol, cfg, k=10)
            assert r and all(i.startswith(pol + ":") for i in r), (pol, r)
    q = "Care Classic TV charges personal comfort items nuclear"
    parent = s.search(q, "care_classic", Config("bm25", parent=True))
    assert len(parent) == len(set(parent))                                  # de-duplicated
    passage = s.search(q, "care_classic", Config("bm25", parent=False))
    assert len(passage) == 10


def test_expansion_inserts_linked_chunk():
    s = Searcher(dense=False)
    src = "care_classic:wording:3.2.6"
    assert "care_classic:wording:3.1.4~1" in s.edges[src]
    plain = s.search("International Second Opinion", "care_classic", Config("bm25"))
    exp = s.search("International Second Opinion", "care_classic", Config("bm25", expand=True))
    assert plain[0] == src or src in plain[:3]
    assert "care_classic:wording:3.1.4~1" in exp[:6]


def test_metrics_and_gold_rules():
    m = metrics(["x", "g1", "y", "z", "w", "g2"], ["g1", "g2"], "g1")
    assert m == dict(recall5=0.5, recall10=1.0, all5=0.0, all10=1.0, mrr_anchor=0.5)
    assert metrics(["a"], ["g"], "g")["mrr_anchor"] == 0.0
    r = dict(qid="Q1", policy_id="care_classic", evidence_ids="care_classic:wording:1", evidence_status="unconfirmed", validator_verdict="accepted")
    assert gold_for(r, {}) == ["care_classic:wording:1"]
    assert gold_for(r, {"Q1": ("bad question", "")}) is None
    assert gold_for(r, {"Q1": ("bad chunk set", "1;2~1")}) == ["care_classic:wording:1", "care_classic:wording:2~1"]
    assert gold_for(dict(r, evidence_status="needs_more_chunks"), {}) is None
    assert gold_for(dict(r, validator_verdict="rejected"), {}) is None
    assert gold_for(dict(r, validator_verdict="rejected"), {"Q1": ("ok", "")}) == ["care_classic:wording:1"]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
