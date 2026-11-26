"""Repair loop for Verifier failures (scripts/app/repair.py, flag `repair` in ask_policy / live_config, default off). Scripted fake model, no network.
Run: PYTHONPATH=scripts .venv/bin/python -m pytest tests/app/test_repair.py -q
The fake provider returns its script in order: composer replies are plain text, critic replies are JSON. A script that is too short raises, so an extra model call fails the test."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "scripts" / "llm"))
import client
from app import ask as A
from app import common
from app import repair as RP
from app.common import passage_dict
from verifier import check_answer

ID = "tata_medicare_plus:wording:3.Excl01"
ID2 = "tata_medicare_plus:wording:3.Excl02~1"
IDS = [ID, ID2]
Q = "How long is the waiting period for pre-existing diseases?"
GOOD_QUOTE = "Expenses related to the treatment of a_ pre-existing Disease (PED) and its direct complications shall be excluded until the expiry of 36 months of continuous coverage"
BAD_QUOTE = "Expenses related to the treatment of a pre-existing Disease are payable from the first day of the policy for every insured person"
# original: right figure, a quote that is not in the passage -> the Verifier refuses it
ORIGINAL = f'Answer: The pre-existing disease waiting period is 36 months of continuous coverage. [{ID}]\n\nClause: "{BAD_QUOTE}" [{ID}]'
FIXED = f'Answer: The pre-existing disease waiting period is 36 months of continuous coverage. [{ID}]\n\nClause: "{GOOD_QUOTE}" [{ID}]'
SHORT_QUOTE = "Expenses related to the treatment of a_ pre-existing Disease (PED) and its direct complications shall be excluded"
FIXED_NO_FIGURE = f'Answer: There is a waiting period before pre-existing diseases are paid. [{ID}]\n\nClause: "{SHORT_QUOTE}" [{ID}]'
FIXED_WRONG_FIGURE = f'Answer: The pre-existing disease waiting period is 77 months of continuous coverage. [{ID}]'      # 77 is nowhere in the passages: a different Verifier failure
NO_PROBLEMS = json.dumps({"problems": []})
PROBLEM = json.dumps({"problems": [{"kind": "changed_meaning", "answer_text": "36 months", "why": "the passage says the waiting period is reduced by prior cover"}]})


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(client, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(client, "USAGE", tmp_path / "usage.csv")
    monkeypatch.setattr(common, "QUEUE", tmp_path / "queue.jsonl")
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    client.set_run("test")


def texts():
    return passage_dict(IDS)


def run_loop(script, original=ORIGINAL):
    client.FakeProvider.reset(script)
    first = check_answer(original, texts(), None, question=Q)
    assert not first["ok"]
    return RP.repair_loop("SYSTEM", A.build_user(Q, IDS, texts()), Q, original, first, texts())


def test_the_original_really_fails_and_the_fix_really_passes():
    assert not check_answer(ORIGINAL, texts(), None, question=Q)["ok"]
    assert check_answer(FIXED, texts(), None, question=Q)["ok"]


def test_repair_is_accepted_when_verifier_critic_and_figures_pass():
    r = run_loop([FIXED, NO_PROBLEMS])
    assert r["accepted"] and r["answer"] == FIXED and r["verifier"]["ok"] and r["critic"]["ok"]
    assert r["calls"] == 2 and len(r["attempts"]) == 1                           # one composer call + one critic call


def test_the_repair_request_carries_the_verifiers_concrete_reasons_and_the_first_answer():
    run_loop([FIXED, NO_PROBLEMS])
    req = client.FakeProvider.calls[0]
    assert req["system"] == "SYSTEM" and "Passages:" in req["user"] and Q in req["user"]
    assert "quoted span is not verbatim" in req["user"] and BAD_QUOTE[:40] in req["user"]
    assert ORIGINAL in req["user"]


def test_a_repair_that_drops_a_figure_of_the_original_is_rejected_before_the_critic():
    # attempt 1 loses "36 months" (different failure from the original quote problem -> a second repair is allowed); attempt 2 is the good one
    r = run_loop([FIXED_NO_FIGURE, FIXED, NO_PROBLEMS])
    assert r["accepted"] and len(r["attempts"]) == 2 and r["calls"] == 3
    assert any("missing" in x and "36" in x for x in r["attempts"][0]["failures"]) and r["attempts"][0]["critic"] is None


def test_a_repair_that_fails_the_same_way_is_not_tried_a_second_time():
    r = run_loop([ORIGINAL.replace("Answer:", "Answer (again):")])             # same bad quote: same failure; the script has no second reply
    assert not r["accepted"] and len(r["attempts"]) == 1 and r["calls"] == 1 and r["answer"] == ORIGINAL


def test_second_repair_only_for_a_different_failure_and_never_a_third():
    r = run_loop([FIXED_WRONG_FIGURE, FIXED_NO_FIGURE])                        # fails differently, then fails again: stop after two repairs
    assert not r["accepted"] and len(r["attempts"]) == 2 and r["calls"] == 2


def test_critic_problem_blocks_the_repair():
    r = run_loop([FIXED, PROBLEM, FIXED, PROBLEM])
    assert not r["accepted"] and r["attempts"][0]["critic"]["ok"] is False and "changed_meaning" in " ".join(r["attempts"][0]["failures"])


def test_budget_error_stops_the_loop_and_does_not_accept(monkeypatch):
    def boom(*a, **k):
        raise client.BudgetReached("cap")
    monkeypatch.setattr(RP.client, "generate", boom)
    first = check_answer(ORIGINAL, texts(), None, question=Q)
    r = RP.repair_loop("S", "U", Q, ORIGINAL, first, texts())
    assert not r["accepted"] and r["calls"] == 0 and "BudgetReached" in r["error"]


def test_lost_figures_treats_months_and_years_as_the_same_figure():
    assert RP.lost_figures("Waiting period 24 months.", "Waiting period 2 years.") == []
    assert RP.lost_figures("Co-payment 20% and Rs 5,000.", "Co-payment 20%.") == [("rs", 5000.0)]


# ---------------- inside ask_policy ----------------
@pytest.fixture
def one_policy(monkeypatch):
    monkeypatch.setattr(A, "retrieve", lambda q, p, k=5: list(IDS))


def queue_rows(tmp_path):
    f = tmp_path / "queue.jsonl"
    return [json.loads(x) for x in f.read_text().splitlines()] if f.exists() else []


def test_flag_off_by_default_no_repair_call_and_the_refusal_stands(one_policy, tmp_path):
    client.FakeProvider.reset([ORIGINAL])
    r = A.ask_policy(Q, "tata_medicare_plus")
    assert r["refused"] and not r.get("repaired") and r.get("repair") is None and len(client.FakeProvider.calls) == 1
    assert [x["reason"] for x in queue_rows(tmp_path)] == ["verifier_refusal"]


def test_flag_on_accepted_repair_replaces_the_answer_and_is_labelled(one_policy, tmp_path):
    client.FakeProvider.reset([ORIGINAL, FIXED, NO_PROBLEMS])
    r = A.ask_policy(Q, "tata_medicare_plus", repair=True)
    assert not r["refused"] and r["repaired"] and r["answer"] == FIXED and r["verifier"]["ok"]
    assert r["repair"]["accepted"] and r["trace"]["repair"]["accepted"] and r["repair"]["original_answer"] == ORIGINAL
    assert queue_rows(tmp_path) == []                                            # nothing for a human to check


def test_flag_on_failed_repair_goes_to_the_review_queue_with_both_attempts(one_policy, tmp_path):
    client.FakeProvider.reset([ORIGINAL, ORIGINAL.replace("Answer:", "Answer (again):")])
    r = A.ask_policy(Q, "tata_medicare_plus", repair=True)
    assert r["refused"] and not r["repaired"] and r["repair"]["accepted"] is False
    rows = queue_rows(tmp_path)
    assert len(rows) == 1 and rows[0]["reason"] == "verifier_refusal" and rows[0]["repair_failed"] is True
    assert rows[0]["first_answer"] == ORIGINAL and "again" in rows[0]["attempts"][0]["answer"] and rows[0]["first_reasons"]


def test_flag_on_does_nothing_when_the_verifier_passes(one_policy):
    client.FakeProvider.reset([FIXED])
    r = A.ask_policy(Q, "tata_medicare_plus", repair=True)
    assert not r["refused"] and not r["repaired"] and r["repair"] is None and len(client.FakeProvider.calls) == 1


def test_live_config_default_is_off():
    from app import assistant
    assert assistant.DEFAULT["repair"] is False


# ---------------- trace view label ----------------
def test_view_labels_a_repaired_answer_and_a_failed_repair(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest

    def show(per):
        rec = dict(id="t", kind="clause question", question="Q?", profile={}, policy="tata_medicare_plus", recorded_at="2026-01-01T00:00:00", cfg={},
                   result=dict(kind="answer", text="a", seconds=1.0, analysis={}, trace={}, per_policy=[per]))
        f = tmp_path / "runs.jsonl"
        f.write_text(json.dumps(rec) + "\n")
        monkeypatch.setenv("REPLAY_FILE", str(f)); monkeypatch.setenv("REWRITE_FILE", str(tmp_path / "none.jsonl"))
        return AppTest.from_file(str(ROOT / "scripts/app/replay_demo.py"), default_timeout=60).run()

    base = dict(policy="tata_medicare_plus", answer=FIXED, abstained=False, ids=IDS)
    at = show(dict(base, refused=False, verifier=dict(ok=True, reasons=[]), repaired=True, repair=dict(accepted=True, original_reasons=["(b) quoted span is not verbatim"])))
    assert not at.exception and any("Repaired answer" in i.value for i in at.info)
    at = show(dict(base, refused=True, verifier=dict(ok=False, reasons=["(b) quoted span is not verbatim"]), repaired=False, repair=dict(accepted=False, original_reasons=["x"])))
    assert any("repair was tried and failed" in c.value for c in at.caption)
    at = show(dict(base, refused=False, verifier=dict(ok=True, reasons=[])))                     # an ordinary answer shows no label
    assert not any("Repaired answer" in i.value for i in at.info)
