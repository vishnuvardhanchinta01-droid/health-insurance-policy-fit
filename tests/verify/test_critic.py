"""Critic tests (no LLM, no network): the model is a scripted fake, so these check the wiring of scripts/app/critic.py: what is sent, how problems become ok / not ok,
and that a failed call never counts as a pass. How well the real model judges is measured in eval/phase10/critic_check.md (25 correct tune answers, 10 injected errors).
There is ONE critic in this project: scripts/app/critic.py, used by the plain-language rewrite (scripts/app/rewrite.py). It is not wired into the default answer path.
Run: .venv/bin/python -m pytest tests/verify/test_critic.py -q"""
from app.critic import critic_check

EV = {"x:wording:3.2": "Pre-existing Diseases are covered after 48 months of continuous coverage. Cataract is covered after 24 months of continuous coverage."}
ANSWER = "Cataract is covered after 24 months [x:wording:3.2]."


def test_no_problem_is_ok_and_costs_one_call(fake_llm):
    calls = fake_llm([])
    r = critic_check("Cataract wait?", ANSWER, EV)
    assert r["ok"] and r["problems"] == [] and r["error"] is None and len(calls) == 1


def test_a_named_problem_fails_with_its_kind_and_reason(fake_llm):
    fake_llm([("changed_meaning", "covered after 24 months", "the passage says 24 months only for cataract")])
    r = critic_check("Q?", ANSWER, EV)
    assert not r["ok"] and r["problems"][0]["kind"] == "changed_meaning" and "cataract" in r["problems"][0]["why"]


def test_unknown_problem_kind_is_ignored(fake_llm):
    fake_llm([("style", "x", "reads badly")])
    assert critic_check("Q?", ANSWER, EV)["ok"]


def test_request_holds_question_answer_labelled_evidence_and_original_only_when_given(fake_llm):
    calls = fake_llm([], [])
    critic_check("Cataract wait?", ANSWER, EV)
    sent = calls[0]["user"]
    assert "QUESTION: Cataract wait?" in sent and "[x:wording:3.2] Pre-existing" in sent and sent.endswith(ANSWER) and "ORIGINAL ANSWER" not in sent
    critic_check("Cataract wait?", "Plain words [1].", {"1": EV["x:wording:3.2"]}, original=ANSWER)
    assert "ORIGINAL ANSWER" in calls[1]["user"] and ANSWER in calls[1]["user"]


def test_a_failed_call_is_never_a_pass(fake_llm):
    fake_llm()                                  # empty script: the fake provider raises
    r = critic_check("Q?", ANSWER, EV)
    assert not r["ok"] and r["error"]
