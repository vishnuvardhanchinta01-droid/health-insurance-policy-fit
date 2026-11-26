"""Multi-policy path (no LLM): each policy gets a single-policy question, the answers are combined in code into one table, and 'page not shown' becomes 'page n/a'.
Run: PYTHONPATH=scripts .venv/bin/python -m pytest tests/app/test_multi_policy.py -q"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "scripts" / "agent"))
from app import analyzer as AN
from app import assistant as A
from app.ask import page_n_a


def test_question_for_one_policy_drops_other_policies_and_all_four():
    q = A.single_policy_question("Compare the pre-existing disease waiting period across all four policies.", "care_classic")
    assert q == "For Care Classic: What is the pre-existing disease waiting period?"


def test_question_for_one_policy_removes_other_names_only():
    q = A.single_policy_question("Is cataract covered under Care Classic and Niva Bupa ReAssure?", "niva_reassure")
    assert q == "For Niva Bupa ReAssure: Is cataract covered under Niva Bupa ReAssure?"
    q = A.single_policy_question("Is cataract covered under Care Classic and Niva Bupa ReAssure?", "care_classic")
    assert q == "For Care Classic: Is cataract covered under Care Classic?"


def test_page_not_shown_becomes_page_na():
    for s in ("(page not shown in the passage)", "(page not given in the passage)", "(page not shown in the retrieved text)"):
        assert page_n_a(f"Clause: \"x\" [a:b:c] {s}") == 'Clause: "x" [a:b:c] page n/a'


def test_page_phrase_variants_and_real_page_numbers():
    assert page_n_a("[a:b:c] (page not shown in the passages)") == "[a:b:c] page n/a"
    assert page_n_a("[a:b:c] (Page unknown)") == "[a:b:c] page n/a"
    assert page_n_a("see (page 12)") == "see (page 12)"


def test_handle_adds_one_policy_instruction(monkeypatch):
    seen = {}
    monkeypatch.setattr(A, "ask_policy", lambda q, p, **k: seen.update({p: k["extra"]}) or _r(p, "Answer: ok [x:y:1]"))
    an = AN.resolve(dict(intent="compare", cost_kind="none", policies=list(AN.POLICIES), rewritten_queries=[], extracted_profile={}, follow_ups=[]), {})
    A.handle("Compare the waiting period across all four policies", analysis=an)
    assert all("first sentence" in e and "Never mention any other policy" in e for e in seen.values())


def test_table_takes_first_sentence_with_number_or_unit():
    per = [_r("care_classic", "Answer: Pre-existing diseases are covered after a wait. The wait is 36 months [care_classic:wording:4.1]. Other."),
           _r("niva_aspire", "Answer: It depends on the plan. See the schedule.")]
    rows = A.combine_table(per).splitlines()
    assert "The wait is 36 months." in rows[2] and "Pre-existing" not in rows[2]
    assert "It depends on the plan." in rows[3]


def _r(p, answer, refused=False, abstained=False):
    return dict(policy=p, answer=answer, refused=refused, abstained=abstained, ids=[], trace=dict(queries=[]), verifier=dict(ok=not refused, reasons=["bad quote"] if refused else []))


def test_table_has_one_row_per_policy_with_citation():
    per = [_r("care_classic", "Answer: The wait is 36 months [care_classic:wording:4.Excl01]. More text."),
           _r("niva_aspire", "Not stated in the provided policy text"),
           _r("tata_medicare_plus", "x", refused=True)]
    rows = A.combine_table(per).splitlines()
    assert rows[0].startswith("| Policy") and len(rows) == 2 + 3
    assert "Care Classic" in rows[2] and "The wait is 36 months" in rows[2] and "care_classic:wording:4.Excl01" in rows[2] and "[care_classic" not in rows[2].split("|")[2]
    assert "Not stated" in rows[3] and "none" in rows[3]
    assert "Refused" in rows[4] and "bad quote" in rows[4]


def test_handle_sends_single_policy_questions_and_returns_table(monkeypatch):
    asked = {}
    def fake_ask(question, p, **k):
        asked[p] = question
        return _r(p, f"Answer: ok [{p}:wording:1.1]")
    monkeypatch.setattr(A, "ask_policy", fake_ask)
    an = AN.resolve(dict(intent="compare", cost_kind="none", policies=list(AN.POLICIES), rewritten_queries=[], extracted_profile={}, follow_ups=[]), {})
    r = A.handle("Compare the waiting period across all four policies", analysis=an)
    assert asked["niva_aspire"] == "For Niva Bupa Aspire: What is the waiting period?" and len(asked) == 4
    assert r["text"].count("\n| ") == 4 and r["kind"] == "answer"
