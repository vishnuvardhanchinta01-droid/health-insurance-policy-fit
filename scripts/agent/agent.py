"""Thin agent: a hand-written tool loop (no framework), at most 6 tool calls per task, tool inputs validated against JSON schemas, tool errors returned to the model.
Rules: the final answer cites chunk ids or engine outputs and must pass the Verifier (tool results are the evidence); a missing profile field (ages, zone or city,
sum insured) gives "ASK: <field>"; nothing found -> "Not stated in the provided policy text" and a row in eval/phase7/review_queue.jsonl.
Every run is saved as eval/phase7/traces/<task_id>.json.
  PYTHONPATH=scripts .venv/bin/python scripts/agent/agent.py --task "..." [--profile '{"ages":[31,29],"city":"Hyderabad","sum_insured":1000000}']
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "agent"))
import tools
from app.common import queue_add
import client
from verifier import check_answer

MAX_CALLS = 6
TRACES = ROOT / "eval/phase7/traces"
SYSTEM = """You help a person compare Indian health-insurance policies using ONLY the tools below. This is decision support on public documents, not insurance advice.
Rules:
1. Never do arithmetic and never state a rupee figure, percentage or number of days that did not come out of a tool result. Copy figures exactly as the tool gives them.
2. Cost questions need ages, a zone or a city, and a sum insured (a bill question also needs the bill items and days in hospital). If one of these is missing from the profile and the question, do NOT call a cost tool and do NOT guess: reply with exactly "ASK: <the missing field>".
3. Cite every clause claim with its chunk id in square brackets, for example [care_classic:wording:4.Excl03]. For engine figures say they come from the cost engine and name the policy. get_params results carry a chunk id: cite it.
4. Where a value comes from the CIS summary, say so ("CIS summary; wording prevails").
5. If the tools find nothing that answers the question, reply "Not stated in the provided policy text" and say what you searched. Do not guess.
6. You may make at most 6 tool calls. Tata prices by deductible variant: if the question does not name one use variant deductible_2L and say so.
7. Multi-year totals and break-even bills come only from multi_year_cost and break_even. State the tool's `assumptions` in one sentence (ages rise each year, rate chart unchanged, annual renewal).
8. When done, reply with the final answer as plain text (short, plain language).
"""


def run_agent(task_id, question, profile=None, save=True, provider=None, model=None):
    """Returns dict(final, tool_calls, steps, verifier, refused, asked, trace_path)."""
    profile = profile or {}
    user = question + ("\n\nProfile known so far (from the form): " + json.dumps(profile) if profile else "\n\nProfile known so far: none")
    messages = [{"role": "user", "content": SYSTEM + "\n\n" + user}]
    specs = tools.tool_specs()
    calls, results, retrieved, t0 = [], [], {}, time.time()
    steps, final, repaired = 0, None, False
    while True:
        steps += 1
        r = client.chat_with_tools(messages, specs, provider=provider, model=model)
        if r["final"]:
            final = r["text"].strip()
            ans_ev = check_answer(final, retrieved, results, question=user)
            if ans_ev["ok"] or final.upper().startswith("ASK:") or repaired:
                verdict = ans_ev
                break
            repaired = True       # one repair turn: show the reasons, ask for a corrected answer
            messages.append({"role": "assistant", "content": final})
            messages.append({"role": "user", "content": "The Verifier rejected your answer:\n" + "\n".join(ans_ev["reasons"]) + "\nRewrite the answer using only figures and citations from the tool results."})
            continue
        tc = r["tool_calls"][0]
        if len(calls) >= MAX_CALLS:
            messages.append({"role": "assistant", "content": "", "tool_calls": [tc]})
            messages.append({"role": "tool", "name": tc["name"], "id": tc.get("id"), "content": json.dumps({"error": "tool-call limit (6) reached; give your final answer now"})})
            final, verdict = "Not stated: tool-call limit reached before an answer was found.", {"ok": False, "reasons": ["tool-call limit reached"]}
            break
        res = tools.run_tool(tc["name"], tc["input"])
        calls.append({"name": tc["name"], "input": tc["input"]})
        results.append(res)
        for p in res.get("passages", []):
            retrieved[p["chunk_id"]] = p["text"]
        for pol in (res.get("policies") or {}).values():
            for e in pol.get("entries", []):
                if e.get("chunk_id") and e.get("quote"):
                    retrieved[e["chunk_id"]] = e["quote"]
        for e in res.get("entries", []):
            if e.get("chunk_id") and e.get("quote"):
                retrieved[e["chunk_id"]] = e["quote"]
        messages.append({"role": "assistant", "content": "", "tool_calls": [tc]})
        messages.append({"role": "tool", "name": tc["name"], "id": tc.get("id"), "content": json.dumps(res, ensure_ascii=False)[:12000]})
    asked = final.upper().startswith("ASK:")
    refused = not verdict["ok"] and not asked
    searched = [c for c in calls if c["name"] == "search_policy"]
    if refused:
        queue_add("verifier_refusal", task=task_id, question=question, answer=final, reasons=verdict["reasons"])
    elif final.lower().startswith("not stated") or "not stated in the provided" in final.lower():
        queue_add("not_stated", task=task_id, question=question, searched=[c["input"] for c in searched] or [c["input"] for c in calls])
    out = dict(task_id=task_id, question=question, profile=profile, final=final, tool_calls=calls, results=results, steps=steps, verifier=verdict, refused=refused, asked=asked,
               seconds=round(time.time() - t0, 1))
    if save:
        TRACES.mkdir(parents=True, exist_ok=True)
        path = TRACES / f"{task_id}.json"
        json.dump(dict(out, messages=messages), open(path, "w"), indent=1, ensure_ascii=False, default=str)
        out["trace_path"] = str(path.relative_to(ROOT))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True)
    ap.add_argument("--profile", default="{}")
    ap.add_argument("--id", default="adhoc")
    a = ap.parse_args()
    client.set_run("agent")
    r = run_agent(a.id, a.task, json.loads(a.profile))
    print(r["final"])
    print("tool calls:", [c["name"] for c in r["tool_calls"]], "| Verifier:", "pass" if r["verifier"]["ok"] else r["verifier"]["reasons"])
