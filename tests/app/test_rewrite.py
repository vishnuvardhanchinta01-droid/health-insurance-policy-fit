"""Rewrite + critic tests with the fake provider: no network, no real LLM call. Run: PYTHONPATH=scripts .venv/bin/python -m pytest tests/app -q"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "scripts" / "llm"))
import client
from app import rewrite as RW

ID = "tata_medicare_plus:wording:3.Excl01"
IDS = [ID, "tata_medicare_plus:wording:3.Excl02~1"]
CLAUSE = "Expenses related to the treatment of a_ pre-existing Disease (PED) and its direct complications shall be excluded until the expiry of 36 months of continuous coverage"
ORIGINAL = (f"Answer: The pre-existing disease waiting period is 36 months of continuous coverage from the inception of the first policy. [{ID}]\n\n"
            f'Clause: "{CLAUSE}" [{ID}] page n/a\n\nWhat to check next:\n- If the sum insured is enhanced, the exclusion applies afresh. [{ID}]')
GOOD = "You have to wait 36 months of continuous cover before a pre-existing disease is paid. [1]\n\nWhat to check yourself:\n- If you raise the sum insured, the wait starts again for the increase. [1]"
OK = json.dumps({"problems": []})


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(client, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(client, "USAGE", tmp_path / "usage.csv")
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    client.set_run("test")


def run(script):
    client.FakeProvider.reset(script)
    return RW.plain_rewrite("How long is the waiting period for pre-existing diseases?", ORIGINAL, IDS)


def test_numbering_and_sources_carry_the_exact_quote():
    numbered, refs = RW.number_refs(ORIGINAL, IDS)
    assert refs == [ID] and f"[{ID}]" not in numbered and "[1]" in numbered
    s = RW.sources(refs, ORIGINAL)[0]
    assert s["n"] == 1 and s["policy"] == "Tata Medicare Plus" and s["page"] != "?" and s["quotes"] == [CLAUSE]


def test_good_rewrite_passes_both_gates():
    r = run([GOOD, OK])
    assert r["ok"] and r["calls"] == 2 and r["text"] == GOOD and r["sources"][0]["chunk_id"] == ID


def test_invented_figure_is_stopped_before_the_critic():
    r = run([GOOD.replace("36 months", "48 months")])
    assert not r["ok"] and "48" in r["reason"] and r["calls"] == 1          # no critic call spent


def test_dropped_figure_is_stopped():
    r = run(["You have to wait a long time before a pre-existing disease is paid. [1]"])
    assert not r["ok"] and "missing" in r["reason"]


def test_line_without_ref_and_unknown_ref_are_stopped():
    assert not run(["You have to wait 36 months. [1]\nSomething else is also true."])["ok"]
    assert not run(["You have to wait 36 months. [2]"])["ok"]


def test_critic_problem_means_fallback():
    bad = json.dumps({"problems": [{"kind": "changed_meaning", "answer_text": "wait", "why": "dropped a condition"}]})
    r = run([GOOD, bad])
    assert not r["ok"] and r["reason"].startswith("critic: changed_meaning") and r["calls"] == 2


def test_critic_failure_counts_as_not_ok():
    client.FakeProvider.reset([GOOD, "not json", "still not json"])
    r = RW.plain_rewrite("q?", ORIGINAL, IDS)
    assert not r["ok"] and r["critic"]["error"]


def test_closest_clauses_need_no_call():
    client.FakeProvider.reset([])
    c = RW.closest_clauses(IDS + ["tata_medicare_plus:wording:3.Excl03"], n=2)
    assert len(c) == 2 and c[0]["title"] and c[0]["page"] != "?" and client.FakeProvider.calls == []
