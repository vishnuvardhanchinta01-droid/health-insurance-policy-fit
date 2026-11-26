"""Live check of follow-up handling: four conversations through conversation.turn() with the real model (about 20 uncached calls).
  LLM_PROVIDER=claude_cli LLM_MAX_CALLS=<count + 30> PYTHONPATH=scripts .venv/bin/python scripts/app/live_followup_check.py | tee eval/phase9/followup_live.txt
Prints, for every turn, the "Answering: ..." line the app shows plus the policies used, and a PASS/FAIL line for what each conversation should do:
  1. "Waiting period for cataract in Care Classic?" then "and the co-payment?"        -> stays on Care Classic
  2. then "same for Niva Aspire?"                                                     -> switches to Niva Aspire
  3. "What's my premium?" then "31 and 29, Hyderabad, 10 lakh"                        -> asks first, then answers the ORIGINAL question
  4. a reset, then "and the co-payment?"                                              -> starts clean (no policy or profile carried; the answering step is stubbed, only the analyzer is live)
The review queue and the agent traces are redirected, so this script leaves eval/phase7/review_queue.jsonl alone.
"""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "scripts" / "agent")); sys.path.insert(0, str(ROOT / "scripts" / "llm"))
import client
import agent
from app import assistant, common, conversation as C

common.QUEUE = Path(tempfile.mkdtemp()) / "review_queue.jsonl"       # queue_add reads this module global at call time
agent.TRACES = ROOT / "eval/phase9/followup_traces"
RESULTS = []


def say(turn_no, message, res):
    pols = [r["policy"] for r in res.get("per_policy", []) if isinstance(r, dict) and r.get("policy")] or res["analysis"].get("policies")
    print(f"  turn {turn_no}: {message!r}")
    print(f"    Answering: {res['standalone']}")
    print(f"    kind={res['kind']}  followup={res['followup']}  policies={pols or '(none named)'}  seconds={res['seconds']}")
    print(f"    text: {' '.join(str(res['text']).split())[:230]}")
    return pols


def check(name, ok, detail=""):
    RESULTS.append((name, ok))
    print(f"  -> {'PASS' if ok else 'FAIL'}: {name}" + (f" ({detail})" if detail else ""))


def conversation_1_and_2():
    st = C.new_state()
    print("\n== Conversation 1: stays on Care Classic ==")
    r1 = C.turn(st, "Waiting period for cataract in Care Classic?")
    p1 = say(1, "Waiting period for cataract in Care Classic?", r1)
    r2 = C.turn(st, "and the co-payment?")
    p2 = say(2, "and the co-payment?", r2)
    low = r2["standalone"].lower()
    check("turn 2 stays on Care Classic", p2 == ["care_classic"] and "care classic" in low and ("co-pay" in low or "copay" in low or "co pay" in low), f"policies={p2}")
    print("\n== Conversation 2 (continues): switches to Niva Aspire ==")
    r3 = C.turn(st, "same for Niva Aspire?")
    p3 = say(3, "same for Niva Aspire?", r3)
    low = r3["standalone"].lower()
    check("turn 3 switches to Niva Aspire", p3 == ["niva_aspire"] and "aspire" in low and "care classic" not in low and ("co-pay" in low or "copay" in low), f"policies={p3}")
    return st


def conversation_3():
    print("\n== Conversation 3: clarify, then answer the ORIGINAL question ==")
    st = C.new_state()
    r1 = C.turn(st, "What's my premium?")
    say(1, "What's my premium?", r1)
    check("turn 1 asks a clarifying question", r1["kind"] == "clarify")
    r2 = C.turn(st, "31 and 29, Hyderabad, 10 lakh")
    say(2, "31 and 29, Hyderabad, 10 lakh", r2)
    prof = st["profile"]
    check("turn 2 answers the original question, not a new one", r2["followup"] == "clarify_answer" and r2["standalone"] == r1["standalone"] and r2["kind"] != "clarify",
          f"kind={r2['kind']}")
    check("profile parsed from the reply", prof.get("ages") == [31, 29] and prof.get("sum_insured") == 1_000_000 and str(prof.get("city", "")).lower() == "hyderabad", str(prof))


def conversation_4(old_state):
    print("\n== Conversation 4: reset starts clean (answering stubbed, analyzer live) ==")
    assert old_state["turns"] and old_state["policies"]            # the old conversation really had something to forget
    st = C.new_state()
    seen = {}
    real = assistant.handle
    assistant.handle = lambda q, profile, policy_choice, cfg=None, analysis=None: (seen.update(question=q, profile=dict(profile), policies=analysis["policies"]) or
                                                                              dict(kind="answer", text="(answering step skipped in this check)", per_policy=[], analysis=analysis, seconds=0))
    try:
        r = C.turn(st, "and the co-payment?")
    finally:
        assistant.handle = real
    say(1, "and the co-payment?", r)
    check("no policy or profile carried after a reset", seen["policies"] == [] and seen["profile"] == {} and r["followup"] == "new" and r["standalone"] == "and the co-payment?",
          f"policies={seen['policies']} profile={seen['profile']} followup={r['followup']}")


def main():
    client.set_run("followup_live")
    print(f"Live follow-up check, provider={client.pick_provider()}, uncached claude_cli calls before: {client.cli_count()}")
    start = client.cli_count()
    old = None
    for name, fn in (("1+2", conversation_1_and_2), ("3", conversation_3)):
        try:
            old = fn() or old
        except client.MaxCallsReached as e:
            print(f"  STOPPED (budget): {e}")
            break
        except Exception as e:                                   # a crash is a finding too: print it and go on
            print(f"  CRASH in conversation {name}: {type(e).__name__}: {e}")
            check(f"conversation {name} runs without an error", False)
    try:
        if old:
            conversation_4(old)
    except Exception as e:
        print(f"  CRASH in conversation 4: {type(e).__name__}: {e}")
        check("conversation 4 runs without an error", False)
    print(f"\nSummary: {sum(ok for _, ok in RESULTS)} of {len(RESULTS)} checks passed; uncached calls used: {client.cli_count() - start}")


if __name__ == "__main__":
    main()
