"""Multi-turn conversations (no LLM, no network): the analyzer runs on the fake provider with scripted JSON replies, and the answering steps
(ask_policy for clause questions, run_agent for cost questions) are replaced by stubs that record what they were asked.
Covers: follow-up rewriting, carrying the policy and the profile forward, the clarify loop re-running the original question, history limits.
Run: .venv/bin/python -m pytest tests/app/test_conversation.py -q"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "scripts" / "agent")); sys.path.insert(0, str(ROOT / "scripts" / "llm"))
import client
import agent
from app import analyzer as AN
from app import assistant as A
from app import conversation as C


def reply(intent="clause", cost_kind="none", policies=(), extracted=None, standalone=None):
    d = dict(intent=intent, cost_kind=cost_kind, policies=list(policies), rewritten_queries=[], extracted_profile=extracted or {}, follow_ups=[])
    if standalone is not None:
        d["standalone_question"] = standalone
    return json.dumps(d)


@pytest.fixture
def env(tmp_path, monkeypatch):
    """Fake provider for the analyzer; stubs for the answerers; no file in eval/ is written."""
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    monkeypatch.setattr(client, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(client, "USAGE", tmp_path / "usage.csv")
    monkeypatch.setattr(A, "queue_add", lambda *a, **k: None)
    rec = {"ask": [], "agent": []}

    def ask(q, p, **k):
        rec["ask"].append(dict(question=q, policy=p, profile=k.get("profile")))
        return dict(policy=p, answer=f"Answer for {p} [{p}:wording:1]", refused=False, abstained=False, ids=[f"{p}:wording:1"], trace=dict(queries=[q]),
                    verifier=dict(ok=True, reasons=[]))

    def run(task_id, question, profile=None, **k):
        rec["agent"].append(dict(question=question, profile=dict(profile or {})))
        return dict(final="The premium is Rs 10,000 (cost engine).", refused=False, tool_calls=[], results=[], verifier=dict(ok=True, reasons=[]))

    monkeypatch.setattr(A, "ask_policy", ask)
    monkeypatch.setattr(agent, "run_agent", run)

    def script(*replies):
        client.FakeProvider.reset(list(replies))
    rec["script"] = script
    rec["calls"] = lambda: client.FakeProvider.calls
    return rec


def test_01_first_message_uses_the_single_turn_prompt(env):
    env["script"](reply(policies=["care_classic"]))
    st = C.new_state()
    r = C.turn(st, "What is the pre-existing disease waiting period under Care Classic?")
    call = env["calls"]()[0]
    assert call["system"] == AN.SYSTEM and "CONVERSATION SO FAR" not in call["user"]       # same prompt as before, so old cache entries still match
    assert r["followup"] == "new" and r["standalone"] == "What is the pre-existing disease waiting period under Care Classic?"
    assert [a["policy"] for a in env["ask"]] == ["care_classic"]


def test_02_follow_up_naming_another_policy_is_rewritten(env):
    env["script"](reply(policies=["care_classic"]),
                  reply(policies=["niva_aspire"], standalone="What is the pre-existing disease waiting period under Niva Bupa Aspire?"))
    st = C.new_state()
    C.turn(st, "What is the pre-existing disease waiting period under Care Classic?")
    r = C.turn(st, "what about Aspire?")
    second = env["calls"]()[1]
    assert second["system"] == AN.FOLLOWUP_SYSTEM and "Customer: What is the pre-existing disease waiting period under Care Classic?" in second["user"]
    assert "Answer for care_classic" in second["user"].split("NEW MESSAGE BELOW.")[0]
    assert env["ask"][-1] == dict(question="What is the pre-existing disease waiting period under Niva Bupa Aspire?", policy="niva_aspire", profile=None)
    assert r["followup"] == "rewritten"


def test_03_follow_up_without_a_policy_stays_on_the_last_policy(env):
    env["script"](reply(policies=["care_classic"]), reply(policies=[], standalone="What is the co-payment?"))
    st = C.new_state()
    C.turn(st, "Does Care Classic have a room rent limit?")
    r = C.turn(st, "and the co-payment?")
    assert env["ask"][-1]["policy"] == "care_classic" and len(env["ask"]) == 2       # one policy, not all four
    assert r["followup"] == "carried_policy"


def test_04_follow_up_asking_about_all_policies_is_not_narrowed(env):
    env["script"](reply(policies=["care_classic"]), reply(intent="compare", policies=[], standalone="Compare the co-payment across all four policies."))
    st = C.new_state()
    C.turn(st, "Does Care Classic have a co-payment?")
    C.turn(st, "compare that across all four policies")
    assert sorted(a["policy"] for a in env["ask"][1:]) == sorted(AN.POLICIES)


def test_05_policy_selector_wins_over_carrying(env):
    env["script"](reply(policies=["care_classic"]), reply(policies=[], standalone="Is maternity covered?"))
    st = C.new_state()
    C.turn(st, "Does Care Classic cover cataract?")
    C.turn(st, "is maternity covered?", policy_choice="niva_reassure")
    assert env["ask"][-1]["policy"] == "niva_reassure"


def test_06_clarify_answer_reruns_the_original_question_without_a_new_analyzer_call(env):
    env["script"](reply(intent="cost", cost_kind="premium", policies=["niva_reassure"]))
    st = C.new_state()
    r1 = C.turn(st, "How much is the yearly premium for Niva Bupa ReAssure?")
    assert r1["kind"] == "clarify" and r1["text"] == AN.CLARIFY["ages"] and st["pending"]
    r2 = C.turn(st, "31 and 29, Hyderabad, 10 lakh")
    assert r2["kind"] == "answer" and r2["followup"] == "clarify_answer" and st["pending"] is None
    assert len(env["calls"]()) == 1                                                       # the stored analysis was re-resolved, not re-asked
    a = env["agent"][-1]
    assert a["question"] == "How much is the yearly premium for Niva Bupa ReAssure?"
    assert a["profile"]["ages"] == [31, 29] and a["profile"]["city"] == "Hyderabad" and a["profile"]["sum_insured"] == 1_000_000
    assert a["profile"]["policies"] == ["niva_reassure"]


def test_07_clarify_one_field_at_a_time(env):
    env["script"](reply(intent="cost", cost_kind="premium", policies=["care_classic"]))
    st = C.new_state()
    C.turn(st, "What would Care Classic cost us per year?")
    r = C.turn(st, "we are 40 and 38")
    assert r["kind"] == "clarify" and r["text"] == AN.CLARIFY["zone"]
    r = C.turn(st, "I live in Pune")
    assert r["kind"] == "clarify" and r["text"] == AN.CLARIFY["sum_insured"]
    r = C.turn(st, "Rs 5,00,000")
    assert r["kind"] == "answer" and env["agent"][-1]["profile"] | {} == {**env["agent"][-1]["profile"], "ages": [40, 38], "city": "Pune", "sum_insured": 500_000}
    assert len(env["calls"]()) == 1


def test_08_a_new_question_instead_of_the_clarify_answer_drops_the_pending_question(env):
    env["script"](reply(intent="cost", cost_kind="premium", policies=["care_classic"]),
                  reply(policies=["care_classic"], standalone="Is cataract covered under Care Classic?"))
    st = C.new_state()
    C.turn(st, "What would Care Classic cost?")
    r = C.turn(st, "Actually, is cataract covered under Care Classic?")
    assert r["kind"] == "answer" and st["pending"] is None and env["agent"] == []
    assert env["ask"][-1]["question"] == "Actually, is cataract covered under Care Classic?"   # only a clarify turn before it, so no history and no rewrite
    assert "CONVERSATION SO FAR" not in env["calls"]()[-1]["user"]


def test_09_profile_from_an_earlier_message_is_carried_forward(env):
    env["script"](reply(policies=["care_classic"], extracted=dict(ages=[45], city="Delhi")),
                  reply(intent="cost", cost_kind="premium", policies=["care_classic"], extracted=dict(sum_insured=1_000_000), standalone="What is the premium for 10 lakh cover?"))
    st = C.new_state()
    C.turn(st, "I am 45 and live in Delhi. Does Care Classic cover cataract?")
    r = C.turn(st, "what would 10 lakh cover cost?")
    assert r["kind"] == "answer"                                                          # no clarifying question: ages and city were carried
    assert env["agent"][-1]["profile"]["ages"] == [45] and env["agent"][-1]["profile"]["city"] == "Delhi"


def test_10_the_form_wins_over_carried_facts(env):
    env["script"](reply(policies=["care_classic"], extracted=dict(city="Delhi")),
                  reply(intent="cost", cost_kind="premium", policies=["care_classic"], standalone="What is the Care Classic premium?"))
    st = C.new_state()
    C.turn(st, "I live in Delhi. What is the room rent limit in Care Classic?")
    C.turn(st, "and the premium?", form_profile=dict(ages=[30], city="Mumbai", sum_insured=500_000))
    assert env["agent"][-1]["profile"]["city"] == "Mumbai"


def test_11_only_recent_turns_are_kept_and_sent(env):
    n = 7
    env["script"](*[reply(policies=["care_classic"], standalone=f"Question {i} about Care Classic?") for i in range(n)])
    st = C.new_state()
    for i in range(n):
        C.turn(st, f"Question {i} about Care Classic?")
    assert len(st["turns"]) == C.MAX_TURNS and st["turns"][0]["question"] == f"Question {n - C.MAX_TURNS} about Care Classic?"
    last = env["calls"]()[-1]["user"]
    assert last.count("Customer:") == C.HISTORY_TURNS and "Question 3 about" in last and "Question 2 about" not in last


def test_12_clarify_turns_are_not_sent_as_history(env):
    env["script"](reply(intent="cost", cost_kind="premium", policies=["care_classic"]),
                  reply(policies=["care_classic"], standalone="Is maternity covered under Care Classic?"))
    st = C.new_state()
    C.turn(st, "What would Care Classic cost?")
    C.turn(st, "31, Hyderabad, 10 lakh")
    C.turn(st, "is maternity covered?")
    hist = env["calls"]()[-1]["user"].split("NEW MESSAGE BELOW.")[0]
    assert "Customer: What would Care Classic cost?" in hist and AN.CLARIFY["ages"] not in hist


def test_13_empty_standalone_falls_back_to_the_message(env):
    env["script"](reply(policies=["care_classic"]), reply(policies=["care_classic"], standalone="  "))
    st = C.new_state()
    C.turn(st, "Is cataract covered under Care Classic?")
    r = C.turn(st, "Is dental treatment covered under Care Classic?")
    assert r["standalone"] == "Is dental treatment covered under Care Classic?" and r["followup"] == "new"


def test_14_bill_answer_with_days(env):
    env["script"](reply(intent="cost", cost_kind="claim", policies=["care_classic"], extracted=dict(ages=[60], city="Delhi", sum_insured=500_000, room_type="single private room")))
    st = C.new_state()
    r = C.turn(st, "I am 60 in Delhi with 5 lakh Care Classic cover and took a single private room. How much will I pay?")
    assert r["kind"] == "clarify" and r["text"] == AN.CLARIFY["bill"]
    C.turn(st, "Rs 1,20,000 for 4 days")
    p = env["agent"][-1]["profile"]
    assert p["bill"] == 120_000 and p["days_in_hospital"] == 4 and p["room_type"] == "single private room"


def test_15_parse_answer_reads_amounts_ages_and_cities():
    m = ["ages", "zone", "sum_insured"]
    assert C.parse_answer("35, 33 and our kid is 6; Bengaluru; 1 crore", m) == dict(ages=[35, 33, 6], city="Bengaluru", sum_insured=10_000_000)
    assert C.parse_answer("50k", ["sum_insured"]) == dict(sum_insured=50_000)
    assert C.parse_answer("1000000", ["sum_insured"]) == dict(sum_insured=1_000_000)
    assert C.parse_answer("What does co-payment mean?", m) == {}                      # a question, not an answer
    assert C.parse_answer("Care Classic and Niva Aspire", ["policies"]) == dict(policies=["care_classic", "niva_aspire"])
    assert C.parse_answer("maternity cover", ["needs"]) == dict(needs="maternity cover")


def test_16_new_state_is_empty():
    assert C.new_state() == {"turns": [], "profile": {}, "policies": [], "pending": None}
