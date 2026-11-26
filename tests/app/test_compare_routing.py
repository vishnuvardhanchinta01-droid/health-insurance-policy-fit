"""Compare-intent fix (no LLM): a comparison of clause terms needs no profile fields and goes to the pipeline; a cost comparison needs ages, zone and sum insured and goes to the agent.
Run: PYTHONPATH=scripts .venv/bin/python -m pytest tests/app -q"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "scripts" / "agent"))
from app import analyzer as AN
from app import assistant as A


def analysis(intent, cost_kind="none", extracted=None, policies=(), profile=None):
    return AN.resolve(dict(intent=intent, cost_kind=cost_kind, policies=list(policies), rewritten_queries=[], extracted_profile=extracted or {}, follow_ups=[]), profile or {})


def test_compare_terms_asks_nothing():       # the failed case: "Compare pre-existing waiting period across all four policies" (false ask for 'parameter' before the fix)
    an = analysis("compare", "none", dict(parameter="pre-existing waiting period"), AN.POLICIES)
    assert an["intent_detail"] == "compare_terms" and an["missing_fields"] == [] and an["clarifying_question"] is None
    an = analysis("compare", "none")           # even when the analyzer extracted nothing, the profile is not asked for
    assert an["missing_fields"] == []


def test_compare_cost_needs_profile():
    an = analysis("compare", "premium", policies=["care_classic", "niva_reassure"])
    assert an["intent_detail"] == "compare_cost" and an["missing_fields"] == ["ages", "zone", "sum_insured"]
    assert an["clarifying_question"] == AN.CLARIFY["ages"]
    full = analysis("compare", "premium", dict(ages=[31, 29], city="Hyderabad", sum_insured=1_000_000))
    assert full["missing_fields"] == []


def test_other_intents_unchanged():
    assert analysis("cost", "premium")["missing_fields"] == ["ages", "zone", "sum_insured"]
    assert analysis("cost", "claim")["missing_fields"] == ["ages", "zone", "sum_insured", "bill", "room_type"]
    assert analysis("fit")["missing_fields"] == ["ages", "zone", "sum_insured", "needs"]
    assert analysis("clause")["missing_fields"] == [] and analysis("other")["missing_fields"] == []


def _stub(monkeypatch):
    calls = {"agent": 0, "pipeline": []}
    import agent
    def fake_agent(*a, **k):
        calls["agent"] += 1
        return dict(refused=False, final="x", tool_calls=[], results=[])
    def fake_ask(question, p, **k):
        calls["pipeline"].append(p)
        return dict(policy=p, answer="a", refused=False, abstained=False, ids=[], trace=dict(queries=[question]), verifier=dict(ok=True, reasons=[]))
    monkeypatch.setattr(agent, "run_agent", fake_agent); monkeypatch.setattr(A, "ask_policy", fake_ask)
    return calls


def test_compare_terms_routes_to_pipeline_not_agent(monkeypatch):
    calls = _stub(monkeypatch)
    r = A.handle("Compare pre-existing waiting period across all four policies", analysis=analysis("compare", "none", dict(parameter="pre-existing waiting period")))
    assert r["kind"] == "answer" and calls["agent"] == 0 and sorted(calls["pipeline"]) == sorted(AN.POLICIES)


def test_compare_cost_routes_to_agent(monkeypatch):
    calls = _stub(monkeypatch)
    an = analysis("compare", "premium", dict(ages=[31, 29], city="Hyderabad", sum_insured=1_000_000))
    r = A.handle("Compare the premium of the four policies for us", analysis=an)
    assert r["kind"] == "answer" and calls["agent"] == 1 and calls["pipeline"] == []
