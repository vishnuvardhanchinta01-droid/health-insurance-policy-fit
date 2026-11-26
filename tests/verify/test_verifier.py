"""Verifier tests. Run: .venv/bin/python -m pytest tests/verify -q"""
import sys

import pytest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "verify"))
from verifier import check_answer, figures
from app.critic import critic_check

P = {"care_classic:wording:4.1": "The Company shall pay up to 1% of the Sum Insured per day for room rent. Waiting period is 30 days from the first policy start date.",
     "care_classic:wording:5.2": "Pre-existing diseases are covered after 36 months of continuous coverage. Co-payment of 20% applies."}


def test_good_answer_passes():
    a = 'Room rent is capped at "up to 1% of the Sum Insured per day" [care_classic:wording:4.1]. The waiting period is 30 days [care_classic:wording:4.1].'
    assert check_answer(a, P)["ok"]


def test_planted_wrong_citation_fails():
    r = check_answer("Room rent is capped at 1% [care_classic:wording:9.9].", P)
    assert not r["ok"] and "(a)" in r["reasons"][0]


def test_planted_wrong_number_days_fails():
    r = check_answer("The waiting period is 45 days [care_classic:wording:4.1].", P)
    assert not r["ok"] and any("45" in x for x in r["reasons"])


def test_planted_wrong_percentage_fails():
    assert not check_answer("Co-payment of 30% applies [care_classic:wording:5.2].", P)["ok"]


def test_correct_percentage_passes():
    assert check_answer("Co-payment of 20% applies [care_classic:wording:5.2].", P)["ok"]


def test_altered_quote_fails_verbatim_check():
    r = check_answer('The policy says "pays up to 2% of the Sum Insured per day" [care_classic:wording:4.1].', P)
    assert not r["ok"] and "(b)" in r["reasons"][0]


def test_quote_ignores_case_and_whitespace():
    assert check_answer('It says "UP TO 1% of the\n Sum Insured per day" [care_classic:wording:4.1].', P)["ok"]


def test_indian_grouping_matches_engine_plain_number():
    out = [{"premium": 120000}]
    assert check_answer("The premium is Rs 1,20,000.", {}, out)["ok"]
    assert not check_answer("The premium is Rs 1,25,000.", {}, out)["ok"]


def test_lakh_words_normalised():
    assert figures("sum insured of Rs 5 lakh") == {("rs", 500000.0)}
    assert check_answer("Cover is Rs 5 lakh.", {}, [{"sum_insured": 500000}])["ok"]


def test_rupee_symbol_and_decimal():
    assert check_answer("You pay ₹12,345.50.", {}, ["total 12345.50"])["ok"]


def test_fraction_in_engine_counts_as_percent():
    assert check_answer("You co-pay 20%.", {}, [{"copay_pct": 0.2}])["ok"]


def test_no_figures_no_citations_passes():
    assert check_answer("Not stated in the provided policy text", {})["ok"]


def test_multiple_reasons_reported():
    r = check_answer("Pay 99% in 77 days [x:y:z].", P)
    assert len(r["reasons"]) == 3


# ---- Phase 8 normalisation fixes (false alarms found in the R2 refusal review) ----
def test_short_quoted_word_does_not_shift_quote_pairing():
    a = 'Room Rent "shall include the associated medical expenses" and the word "associated" is not defined.\n\nClause: "Medical expenses directly related to the hospitalization" [care_classic:wording:4.1].'
    chunks = {"care_classic:wording:4.1": "Room Rent shall include the associated medical expenses. Medical expenses directly related to the hospitalization would be payable."}
    assert check_answer(a, chunks)["ok"]


def test_planted_quote_still_fails_after_pairing_fix():
    a = 'It says "Medical expenses are never payable under any condition" [care_classic:wording:4.1].'
    assert "(b)" in check_answer(a, P)["reasons"][0]


def test_quote_split_by_column_noise_passes_but_wrong_words_fail():
    chunk = {"x:wording:5.1": "which a claim may | At least 48 hours prior to the Insured Person's\nbe made admission to Hospital."}      # 2 noise words inside the quote
    assert check_answer('The wording says "At least 48 hours prior to the Insured Person\'s admission" [x:wording:5.1].', chunk)["ok"]
    assert not check_answer('The wording says "At least 72 hours prior to the Insured Person\'s admission" [x:wording:5.1].', chunk)["ok"]


def test_skip_longer_than_three_words_fails():
    chunk = {"x:wording:5.1": "At least 48 hours prior to the Insured Person's be made and that treatment requires admission to Hospital."}
    assert not check_answer('The wording says "At least 48 hours prior to the Insured Person\'s admission" [x:wording:5.1].', chunk)["ok"]


def test_dropped_negation_or_qualifier_fails():
    chunk = {"x:wording:6": "Claims are not payable during the first 30 days. Cover applies only to accidents, except in Zone 1. Benefits are payable other than for dental care."}
    for bad in ('"Claims are payable during the first 30 days"', '"Cover applies to accidents, except in Zone 1"', '"Cover applies only to accidents, in Zone 1"', '"Benefits are payable than for dental care"'):
        assert not check_answer(f"The wording says {bad} [x:wording:6].", chunk)["ok"], bad
    assert check_answer('The wording says "Claims are not payable during the first 30 days" [x:wording:6].', chunk)["ok"]


def test_ligature_and_slash_spacing():
    chunk = {"x:wording:1": "Hospitalisation for evaluation/ diagnostic purpose is excluded. The ﬁrst policy year counts."}
    assert check_answer('Annexure lists "Hospitalisation for evaluation/diagnostic purpose" [x:wording:1] and "the first policy year counts" [x:wording:1].', chunk)["ok"]


def test_number_word_matches_digits():
    chunk = {"x:wording:4.9": "Grace period shall be fifteen days where premium payment mode is monthly and thirty days in all other cases."}
    assert check_answer("The grace period is 15 days for monthly mode and 30 days otherwise [x:wording:4.9].", chunk)["ok"]
    assert not check_answer("The grace period is 45 days [x:wording:4.9].", chunk)["ok"]


def test_indian_grouping_and_lakh():
    chunk = {"x:wording:2": "The Sum Insured options include Rs. 5 Lakh and Rs 10,00,000."}
    assert check_answer("You can choose Rs 5,00,000 or Rs 10 lakh [x:wording:2].", chunk)["ok"]
    assert not check_answer("You can choose Rs 7,50,000 [x:wording:2].", chunk)["ok"]


def test_figure_typed_by_the_customer_is_not_invented():
    a = "Your accumulated additions of Rs 2,00,000 will be reduced [x:wording:3]."
    chunk = {"x:wording:3": "Loyalty Additions shall be reduced in proportion."}
    assert not check_answer(a, chunk)["ok"]
    assert check_answer(a, chunk, question="My loyalty additions are Rs 2,00,000. What happens if I reduce the sum insured?")["ok"]


# ---- Phase 1 review fixes (23-24 Nov): a citation is required and each figure must be in the chunk its sentence cites ----
# The three wrong answers the review found passing (REVIEW.md finding 1), against one passage: PED waiting 48 months, cataract 24 months.
PED = {"x:wording:3.2": "Pre-existing Diseases are covered after 48 months of continuous coverage. Cataract is covered after 24 months of continuous coverage.",
       "x:wording:4.1": "Maternity expenses are covered after a waiting period of 9 months."}


def test_review_miss_uncited_claim_is_now_refused():
    r = check_answer("Yes, maternity is fully covered with no waiting period.", PED)
    assert not r["ok"] and "(d)" in r["reasons"][0]


def test_uncited_abstention_still_passes():
    assert check_answer("Not stated in the provided policy text.", PED)["ok"]
    assert check_answer("The passages do not say whether dental treatment is covered.", PED)["ok"]


def test_tool_answer_needs_no_chunk_citation():
    assert check_answer("The premium is Rs 12,000.", PED, [{"premium": 12000}])["ok"]


# The two answers below pass the Verifier (it checks provenance, not meaning); the critic (scripts/app/critic.py) is the second line, used on the plain-language rewrite.
# Here its model is a scripted fake, so these tests show the wiring only (a named problem means "not ok"); they do NOT show that the real model catches these two answers:
# those two exact answers were never sent to the real critic. The real evidence is eval/phase10/critic_check.md (10 of 10 injected errors rejected, 5 dropped negations
# and 5 added unsupported sentences, all of which this Verifier passes).
def test_review_miss_right_number_wrong_benefit(fake_llm):
    a = "Cataract is covered after 48 months [x:wording:3.2]."
    assert check_answer(a, PED)["ok"]                                                          # known limit of the Verifier
    fake_llm([("changed_meaning", "48 months", "the passage gives 24 months for cataract; 48 months is the pre-existing disease wait")])
    r = critic_check("How long is the cataract wait?", a, {"x:wording:3.2": PED["x:wording:3.2"]})
    assert not r["ok"] and "24 months" in r["problems"][0]["why"]


def test_review_miss_negated_paraphrase(fake_llm):
    a = "Pre-existing diseases are covered from day one with no waiting period [x:wording:3.2]."
    assert check_answer(a, PED)["ok"]                                                          # known limit of the Verifier
    fake_llm([("changed_meaning", "covered from day one", "the passage says they are covered only after 48 months of continuous coverage")])
    assert not critic_check("Is there a wait for pre-existing diseases?", a, {"x:wording:3.2": PED["x:wording:3.2"]})["ok"]


def test_figure_must_be_in_the_chunk_its_sentence_cites():
    r = check_answer("Maternity is covered after 48 months [x:wording:4.1].", PED)       # 48 is in another retrieved chunk, not the cited one
    assert not r["ok"] and "(e)" in r["reasons"][0]
    assert check_answer("Maternity is covered after 9 months [x:wording:4.1]. Pre-existing diseases wait 48 months [x:wording:3.2].", PED)["ok"]


def test_citation_after_the_full_stop_belongs_to_that_sentence():
    assert check_answer("Maternity is covered after 9 months. [x:wording:4.1]", PED)["ok"]
    assert not check_answer("Maternity is covered after 24 months. [x:wording:4.1]", PED)["ok"]


def test_months_and_years_are_checked_and_converted():
    assert not check_answer("Pre-existing diseases wait 36 months [x:wording:3.2].", PED)["ok"]
    assert check_answer("Pre-existing diseases wait 4 years [x:wording:3.2].", PED)["ok"]            # 48 months
    assert check_answer("Cataract waits 2 years [x:wording:3.2].", PED)["ok"]                        # 24 months
    chunk = {"x:wording:5.2.5": "A claim notified 12 calendar months after the event shall not be admissible."}
    assert check_answer("A claim notified after 12 months is not admissible [x:wording:5.2.5].", chunk)["ok"]


def test_compound_number_words():
    chunk = {"x:wording:3": "Pre-existing diseases are covered after forty-eight months."}
    assert check_answer("They are covered after 48 months [x:wording:3].", chunk)["ok"]
