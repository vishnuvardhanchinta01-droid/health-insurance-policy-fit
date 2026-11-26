#!/usr/bin/env python3
"""Step 3b evaluation on the final set (65 questions: 59 answerable, 6 not stated). Resumable; every LLM call is cached.
  answers  --rungs R0c,R1,R2,R3      write eval/phase7/ladder_answers.csv (+ timings in ladder_runs.jsonl)
  messy-make                         20 tune questions rewritten to keyword/typo form -> eval/phase7/messy_queries.csv
  messy-run                          retrieval (support-found@5) and answers with and without the analyzer -> messy_answers.csv
  clarify                            12 prepared cases, gold from the fixed table -> eval/phase7/clarify_results.csv
Rungs (revised after Step 3 chose HyDE): R1 = R0c + HyDE retrieval (M3); R2 = R1 + prompt v3 + analyzer follow-ups; R3 = R2 + paraphrase; R1a (side rung) = R0c + analyzer rewrites fused. Original text follows. R0 = D-new from Round 2 (agent backend, already in eval/round2/answers_r2.csv, not rerun). R0c = the same pipeline through the client (frozen retrieval, prompt v2, no analyzer):
the baseline for the rungs below, because R1..R3 use the client too (a different answering backend than R0).
R1 = R0c + analyzer rewrites (question + <=3 rewrites, RRF k=60, frozen xref expansion)   R2 = R1 + prompt v3 (plain answer, quote, documents and deadlines, what to check next)
R3 = R2 + paraphrase pass (second LLM call; Verifier runs again; the paraphrase is dropped if it fails the Verifier).
"""
import argparse, csv, json, random, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
for sub in ("retrieval", "llm", "verify", "round2", "eval", "round3"):
    sys.path.insert(0, str(ROOT / "scripts" / sub))
import client
from app import analyzer as AN
from app.ask import ask_policy
from app.assistant import paraphrase
from app.common import passage_dict
from query_rewrite import fuse_search

FINAL = ROOT / "eval/questions_v2_final.csv"
ANS, RUNS, AF = ROOT / "eval/phase7/ladder_answers.csv", ROOT / "eval/phase7/ladder_runs.jsonl", ROOT / "eval/phase7/analyzer_final.jsonl"
COLS = ["run", "split", "system", "batch", "opaque_id", "qid", "question", "answer", "cites", "cited_chunk_ids", "retrieved_ids", "abstained", "prompt_sha256", "refused", "calls", "seconds"]
FLAGGED = {"final-reassure-05-h", "final-reassure-04-q2", "final-care-06-q2"}


def load_jsonl(p):
    return {(r["rung"], r["qid"]): r for r in map(json.loads, open(p))} if p.exists() else {}


def analyzer_for(q, store):
    """The analyzer output for a question (one haiku call), with the seconds it took the first time. Missing-field checks are not applied to the final set (all clause questions)."""
    if q["qid"] in store:
        return store[q["qid"]]
    t = time.time()
    a = AN.analyze(q["question"], {}, [q["policy_id"]])
    rec = dict(qid=q["qid"], analysis=a, seconds=round(time.time() - t, 1))
    with open(AF, "a") as f:
        f.write(json.dumps(rec) + "\n")
    store[q["qid"]] = rec
    return rec


def answers(rungs, max_calls=None):
    client.set_run("ladder", max_calls)
    qs = list(csv.DictReader(open(FINAL, encoding="utf-8")))
    done = load_jsonl(RUNS)
    astore = {r["qid"]: r for r in map(json.loads, open(AF))} if AF.exists() else {}
    for rung in rungs:
        for q in qs:
            if (rung, q["qid"]) in done:
                continue
            t0 = time.time()
            calls = 1
            rewrites, extra, version, method, asecs = None, "", "v2", None, 0
            if rung == "R1a":                       # side rung: analyzer rewrites fused (the M2-style use of the analyzer's queries)
                rec = analyzer_for(q, astore); rewrites = rec["analysis"]["rewritten_queries"]; calls += 1; asecs = rec["seconds"]
            if rung in ("R1", "R2", "R3"):          # Step 3 result: HyDE (M3) retrieval, one extra LLM call that sees only question, policy name and outline
                method = "m3"; calls += 1
            if rung in ("R2", "R3"):                # composer v3 uses the analyzer's follow-ups
                rec = analyzer_for(q, astore); calls += 1; asecs = rec["seconds"]
                version = "v3"
                extra = ("\n\nSuggested follow-ups (use only if a passage supports them): " + "; ".join(rec["analysis"]["follow_ups"])) if rec["analysis"]["follow_ups"] else ""
            r = ask_policy(q["question"], q["policy_id"], version=version, rewrites=rewrites, extra=extra, log_queue=False, method=method)
            text = r["answer"]
            if rung == "R3" and not r["refused"] and not r["abstained"]:
                new = paraphrase(text, passage_dict(r["ids"]))
                calls += 1
                text = new or text
            secs = r["seconds"] + asecs
            rec = dict(rung=rung, qid=q["qid"], answer=text, retrieved_ids=";".join(r["ids"]), refused=r["refused"], abstained=r["abstained"], reasons=r["verifier"]["reasons"], calls=calls, seconds=round(secs, 1))
            with open(RUNS, "a") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            done[(rung, q["qid"])] = rec
            print(rung, q["qid"], "refused" if r["refused"] else "ok", flush=True)
    rows = []
    qd = {q["qid"]: q for q in qs}
    for (rung, qid), r in done.items():
        cited = [c for c in dict.fromkeys(__import__("re").findall(r"\[([A-Za-z0-9_]+:[A-Za-z0-9_]+:[^\]\s]+)\]", r["answer"])) if c in r["retrieved_ids"].split(";")]
        rows.append(dict(run=f"ladder_{rung}", split="final", system="D", batch=0, opaque_id=qid, qid=qid, question=qd[qid]["question"], answer=r["answer"], cites="", cited_chunk_ids=";".join(cited),
                         retrieved_ids=r["retrieved_ids"], abstained=r["abstained"], prompt_sha256="", refused=r["refused"], calls=r["calls"], seconds=r["seconds"]))
    with open(ANS, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS); w.writeheader(); w.writerows(rows)
    print("answers written:", len(rows))


# ---------------- messy-query test ----------------
MESSY = ROOT / "eval/phase7/messy_queries.csv"


def messy_make():
    client.set_run("messy_make")
    qs = [q for q in csv.DictReader(open(ROOT / "eval/questions_v2.csv", encoding="utf-8")) if q["split"] == "tune" and q["type"] == "answerable"]
    pick = sorted(random.Random(42).sample(qs, 20), key=lambda q: q["qid"])
    rows = []
    for i, q in enumerate(pick):
        style = "keyword" if i % 2 == 0 else "typo"
        instr = ("Rewrite the customer question as a messy search the way real users type it. Style 'keyword': a terse 3 to 8 word keyword string, no verbs, no question mark (example: 'floater max claim all members'). "
                 "Style 'typo': a short casual version with two or three spelling mistakes (example: 'can agent recieve my notice'). Keep the same meaning, keep the policy name if the question has one, add nothing new. Reply with JSON {\"messy\": \"...\"}.")
        m = client.generate(instr, f"Style: {style}\nQuestion: {q['question']}", json_schema={"type": "object", "properties": {"messy": {"type": "string"}}, "required": ["messy"]}, bulk=True)["messy"]
        rows.append(dict(qid=q["qid"], policy_id=q["policy_id"], style=style, original=q["question"], messy=m))
    with open(MESSY, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(len(rows), "messy queries ->", MESSY)


def messy_run():
    client.set_run("messy_run")
    from score_v2 import question_metrics
    rows = list(csv.DictReader(open(MESSY, encoding="utf-8")))
    qs = {q["qid"]: q for q in csv.DictReader(open(ROOT / "eval/questions_v2.csv", encoding="utf-8"))}
    nbs = {n["neighbourhood_id"]: n for n in map(json.loads, open(ROOT / "eval/neighbourhoods_v2.jsonl"))}
    from query_rewrite import run_method
    res, out_ans = {"without": [], "with": []}, []
    for r in rows:
        q = qs[r["qid"]]
        a = AN.analyze(r["messy"], {}, [r["policy_id"]])
        for arm, rw in (("without", None), ("with", a["rewritten_queries"])):
            ids = run_method("baseline", r["messy"], r["policy_id"], k=10) if rw is None else fuse_search([r["messy"]] + rw, r["policy_id"], k=10)
            res[arm].append(question_metrics(ids, nbs[q["neighbourhood_id"]], q)["support_found5"])
            ans = ask_policy(r["messy"], r["policy_id"], version="v2", rewrites=rw, log_queue=False)
            out_ans.append(dict(run=f"messy_{arm}", split="tune", system="D", batch=0, opaque_id=r["qid"], qid=r["qid"], question=r["messy"], answer=ans["answer"], cites="", cited_chunk_ids="",
                                retrieved_ids=";".join(ans["ids"]), abstained=ans["abstained"], prompt_sha256=""))
    for arm in res:
        print(f"messy {arm} analyzer: support-found@5 = {sum(res[arm]) / len(res[arm]):.3f} (n={len(res[arm])})")
    with open(ROOT / "eval/phase7/messy_answers.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out_ans[0])); w.writeheader(); w.writerows(out_ans)
    json.dump({k: sum(v) / len(v) for k, v in res.items()}, open(ROOT / "eval/phase7/messy_retrieval.json", "w"))


# ---------------- clarifying-question accuracy ----------------
FORM = dict(ages=[31, 29], city="Hyderabad", sum_insured=1_000_000)
CASES = [   # (question, profile from the form, expected first missing field or None)
    ("What would the yearly premium be on Niva Bupa ReAssure? We live in Pune and want 10 lakh cover.", {}, "ages"),
    ("What would Niva Bupa Aspire cost for me per year? I am 40 and want 5 lakh cover.", {}, "zone"),
    ("What would Care Classic cost per year for my wife and me, ages 45 and 42, in Delhi?", {}, "sum_insured"),
    ("We are 35 and 33, live in Mumbai and have a 10 lakh policy. How much will the insurer pay for a hospital stay?", {}, "bill"),
    ("Which policy suits us best? We are 30 and 28, live in Hyderabad and want 10 lakh cover.", {}, "needs"),
    ("Compare Care Classic and Niva Bupa ReAssure for me.", {}, "parameter"),
    ("Does Care Classic cover AYUSH treatment?", {}, None),
    ("What is the yearly premium for Niva Bupa ReAssure for ages 31 and 29 in Hyderabad with a 10 lakh sum insured?", {}, None),
    ("How much would Niva Bupa ReAssure cost per year?", FORM, None),
    ("Compare the pre-existing disease waiting period across all four policies.", {}, None),
    ("We are 62 and 60 in Delhi, want 10 lakh cover and Mr Sharma has type 2 diabetes. Which of the four policies fits us?", {}, None),
    ("What is the free-look period of Niva Bupa Aspire?", {}, None),
]


def clarify():
    client.set_run("clarify")
    rows = []
    for q, prof, gold in CASES:
        a = AN.analyze(q, prof, list(AN.POLICIES))
        asked = a["clarifying_question"] is not None
        got = a["missing_fields"][0] if a["missing_fields"] else None
        rows.append(dict(question=q, form_profile=json.dumps(prof), gold_missing=gold, intent=a["intent"], cost_kind=a["cost_kind"], got_missing=got, clarifying_question=a["clarifying_question"],
                         asked=asked, correct=(asked == (gold is not None)), right_field=(got == gold)))
    with open(ROOT / "eval/phase7/clarify_results.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    should = [r for r in rows if r["gold_missing"]]
    shouldnt = [r for r in rows if not r["gold_missing"]]
    print(f"asked when it should: {sum(r['asked'] for r in should)}/{len(should)} (right field {sum(r['right_field'] for r in should)}/{len(should)}); not asked when it should not: {sum(not r['asked'] for r in shouldnt)}/{len(shouldnt)}; total correct {sum(r['correct'] for r in rows)}/12")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd"); ap.add_argument("--rungs", default="R0c,R1,R2,R3"); ap.add_argument("--max-calls", type=int)
    a = ap.parse_args()
    {"answers": lambda: answers(a.rungs.split(","), a.max_calls), "messy-make": messy_make, "messy-run": messy_run, "clarify": clarify}[a.cmd]()
