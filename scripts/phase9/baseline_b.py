#!/usr/bin/env python3
"""Phase 9 item 5: Baseline B = the whole wording of the question's policy pasted into the prompt (no retrieval).
  tokens   print tokens per policy wording (chars/4 estimate, same rule as scripts/run_baseline.py) and the estimate for 65 questions
  subset   write eval/phase9/baseline_b_subset.json (stratified, fixed seed) if the estimate is above 1.5M, else all 65
  run      answer the questions with B (prompt v2 rules, same model as the ladder); resumable, every call cached, budget stop saves what is done
  judge    Haiku judge (judge_llm.py, same judge_v2.md prompt, batches of 8) for B and for A, C, D-old on the same questions
  table    eval/phase9/baseline_b_table.csv: B next to A, C, D-old, D-new, R0c..R1a on the same questions
Context given to B: the wording chunks of that policy in page order, each under a "[page N]" line with its chunk id in front, so prompt v2 rule 4 (cite chunk ids) can be followed.
The CIS is not included (B = wording only).
"""
import argparse, csv, json, os, random, sys, time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
for sub in ("", "llm", "round2", "phase7", "retrieval", "verify"):
    sys.path.insert(0, str(ROOT / "scripts" / sub) if sub else str(ROOT / "scripts"))
import client

FINAL = ROOT / "eval/questions_v2_final.csv"
OUT = ROOT / "eval/phase9"
SUBSET, ANS, RAW = OUT / "baseline_b_subset.json", OUT / "baseline_b_answers.csv", OUT / "baseline_b_runs.jsonl"
POLICIES = ("tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire")
LIMIT = 1_500_000
SEED = 9
COLS = ["run", "split", "system", "batch", "opaque_id", "qid", "question", "answer", "cites", "cited_chunk_ids", "retrieved_ids", "abstained", "prompt_sha256"]


def est(text):
    return len(text) // 4


def questions():
    return list(csv.DictReader(open(FINAL, encoding="utf-8")))


def wording_context(policy):
    """Wording chunks of one policy, in page order, under [page N] lines."""
    ch = [json.loads(l) for l in open(ROOT / f"data/parsed/chunks/{policy}.jsonl", encoding="utf-8")]
    ch = [c for c in ch if c["doc_type"] == "wording"]
    ch.sort(key=lambda c: (c["page_start"], c["chunk_id"]))     # stable page order; chunk ids break ties
    out, page = [], None
    for c in ch:
        if c["page_start"] != page:
            page = c["page_start"]
            out.append(f"[page {page}]")
        out.append(f"[{c['chunk_id']}] {c['text'].strip()}")
    return "\n\n".join(out)


def system_text():
    from app.ask import system_prompt
    return system_prompt("v2")


def build_user(policy, question):
    return f"Policy wording (all pages, in order):\n{wording_context(policy)}\n\nQuestion: {question}"


def cmd_tokens():
    sysn = est(system_text())
    per = {p: est(wording_context(p)) for p in POLICIES}
    qs = questions()
    total = 0
    for p in POLICIES:
        n = sum(q["policy_id"] == p for q in qs)
        print(f"{p:20} wording ~{per[p]:>6,} tokens  questions {n:>2}  -> {n * (per[p] + sysn + 40):>9,}")
        total += n * (per[p] + sysn + 40)
    print(f"estimated input tokens for {len(qs)} questions: about {total:,} (limit {LIMIT:,}); {'ABOVE the limit: run the 30-question subset' if total > LIMIT else 'within the limit: run all'}")
    return total


def make_subset():
    qs = questions()
    ns = [q for q in qs if q["type"] == "not_stated"]
    ans = [q for q in qs if q["type"] == "answerable"]
    rng = random.Random(SEED)
    chosen = []
    for p in POLICIES:                                     # 24 answerable = 6 per policy; inside a policy, round-robin over difficulty groups
        groups = defaultdict(list)
        for q in sorted((q for q in ans if q["policy_id"] == p), key=lambda q: q["qid"]):
            groups[q["difficulty"]].append(q)
        for g in groups.values():
            rng.shuffle(g)
        order = sorted(groups, key=lambda d: (-len(groups[d]), d))
        pick = []
        while len(pick) < 6:
            for d in order:
                if groups[d] and len(pick) < 6:
                    pick.append(groups[d].pop())
        chosen += pick
    ids = [q["qid"] for q in chosen + ns]
    json.dump(dict(seed=SEED, n=len(ids), qids=sorted(ids), rule="all 6 not_stated + 6 answerable per policy, round-robin over difficulty groups, random.Random(9)"), open(SUBSET, "w"), indent=1)
    c = Counter((q["policy_id"], q["difficulty"]) for q in chosen + ns)
    print(len(ids), "questions ->", SUBSET)
    print(" by difficulty:", dict(Counter(q["difficulty"] for q in chosen + ns)))
    print(" by policy:", dict(Counter(q["policy_id"] for q in chosen + ns)))


def selected():
    qs = questions()
    if SUBSET.exists():
        keep = set(json.load(open(SUBSET))["qids"])
        qs = [q for q in qs if q["qid"] in keep]
    return qs


def cmd_run():
    client.set_run("baseline_b")
    done = {}
    if RAW.exists():
        done = {r["qid"]: r for r in map(json.loads, open(RAW))}
    system = system_text()
    for q in selected():
        if q["qid"] in done:
            continue
        user = build_user(q["policy_id"], q["question"])
        before = client.cli_count()
        t0 = time.time()
        try:
            text = client.generate(system, user)
        except client.MaxCallsReached:
            print(f"STOPPED (call budget). {len(done)} done, {len(selected()) - len(done)} remain. Raise LLM_MAX_CALLS and rerun the same command.")
            sys.exit(3)
        except client.LimitReached:
            print(f"STOPPED (usage limit). {len(done)} done, {len(selected()) - len(done)} remain.")
            sys.exit(3)
        secs = round(time.time() - t0, 1)
        cached = client.cli_count() == before
        rec = dict(qid=q["qid"], answer=text, est_input_tokens=est(system) + est(user), seconds=secs, cached=cached)
        with open(RAW, "a") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        done[q["qid"]] = rec
        print(q["qid"], f"{secs}s", "cached" if cached else "", flush=True)
    write_answers(done)


def write_answers(done):
    import re
    qd = {q["qid"]: q for q in questions()}
    rows = []
    for qid, r in done.items():
        text = r["answer"]
        cites = list(dict.fromkeys(re.findall(r"\[([A-Za-z0-9_]+:[A-Za-z0-9_]+:[^\]\s]+)\]", text)))
        abst = text.strip().lower().startswith("not stated") or ("not stated in the provided policy text" in text.lower() and "[" not in text)
        rows.append(dict(run="p9_B", split="final", system="B", batch=0, opaque_id=qid, qid=qid, question=qd[qid]["question"], answer=text, cites="", cited_chunk_ids=";".join(cites),
                         retrieved_ids="", abstained=abst, prompt_sha256=""))
    with open(ANS, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS); w.writeheader(); w.writerows(rows)
    print("answers written:", len(rows), "->", ANS)


def subset_rows(src, label, newlabel):
    keep = {q["qid"] for q in selected()}
    return [dict(r, run=newlabel) for r in csv.DictReader(open(ROOT / src, encoding="utf-8")) if r["run"] == label and r["qid"] in keep]


JUDGED = ROOT / "eval/phase9/baseline_b_judgements.csv"


def cmd_judge(which):
    os.environ.setdefault("JUDGE_TAG", "haiku"); os.environ.setdefault("JUDGE_PROVIDER", "claude_cli"); os.environ.setdefault("JUDGE_MODEL", "haiku")
    import judge_llm as JL
    JL.OUT = JUDGED                                       # separate file: eval/phase7/judgements_haiku.csv stays as it was
    client.set_run("baseline_b_judge")
    srcs = {"B": (str(ANS.relative_to(ROOT)), "p9_B"), "A": ("eval/round2/answers_r2.csv", "final_A"), "C": ("eval/round2/answers_r2.csv", "final_C"), "Dold": ("eval/round2/answers_r2.csv", "final_Dold")}
    for name in which:
        src, label = srcs[name]
        if name != "B":                                   # same questions as the B subset; written to a file so the judge script sees only those rows
            rows = subset_rows(src, label, f"p9_{name}")
            src = f"eval/phase9/baseline_b_subset_{name}.csv"
            with open(ROOT / src, "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
            label = f"p9_{name}"
        JL.judge_run(f"p9_{name}", src, label, "eval/questions_v2_final.csv", "eval/neighbourhoods_v2_final.jsonl")
        print("judged", name)


def cmd_table():
    keep = {q["qid"] for q in selected()}
    qd = {q["qid"]: q for q in questions()}
    sources = [("A (LLM only)", "eval/phase9/baseline_b_judgements.csv", "g_haiku_p9_A"), ("B (wording pasted)", "eval/phase9/baseline_b_judgements.csv", "g_haiku_p9_B"),
               ("C (naive RAG)", "eval/phase9/baseline_b_judgements.csv", "g_haiku_p9_C"), ("D-old", "eval/phase9/baseline_b_judgements.csv", "g_haiku_p9_Dold"),
               ("D-new", "eval/phase7/judgements_haiku.csv", "g_haiku_final_Dnew"),
               ("R0c", "eval/phase7/judgements_haiku.csv", "g_haiku_ladder_R0c"), ("R1 (HyDE) default", "eval/phase7/judgements_haiku.csv", "g_haiku_ladder_R1"),
               ("R2", "eval/phase7/judgements_haiku.csv", "g_haiku_ladder_R2"), ("R3", "eval/phase7/judgements_haiku.csv", "g_haiku_ladder_R3"), ("R1a", "eval/phase7/judgements_haiku.csv", "g_haiku_ladder_R1a")]
    rows = []
    for name, path, run in sources:
        js = [r for r in csv.DictReader(open(ROOT / path)) if r["run"] == run and r["qid"] in keep]
        c = Counter(r["verdict"] for r in js)
        rows.append(dict(system=name, n=len(js), correct=c["correct"], partly_correct=c["partly_correct"], wrong=c["wrong"], rightly_abstained=c["rightly_abstained"],
                         wrongly_abstained=c["wrongly_abstained"], unsupported_addition=sum(r["unsupported_addition"] == "True" for r in js),
                         correct_plus_rightly_abstained=c["correct"] + c["rightly_abstained"], other_verdicts=json.dumps({k: v for k, v in c.items() if k not in ("correct", "partly_correct", "wrong", "rightly_abstained", "wrongly_abstained")})))
    with open(OUT / "baseline_b_table.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    for r in rows:
        print(f"{r['system']:22} n={r['n']:>2} correct {r['correct']:>2} partly {r['partly_correct']:>2} wrong {r['wrong']:>2} rightly-abst {r['rightly_abstained']} wrongly-abst {r['wrongly_abstained']:>2} unsupp {r['unsupported_addition']} {r['other_verdicts'] if r['other_verdicts'] != '{}' else ''}")
    if RAW.exists():
        rs = [json.loads(l) for l in open(RAW)]
        us = {r["qid"]: r for r in rs}
        print(f"B: est input tokens per question mean {sum(r['est_input_tokens'] for r in us.values()) / len(us):,.0f}; seconds per question (uncached calls only) mean {sum(r['seconds'] for r in us.values() if not r['cached']) / max(1, sum(not r['cached'] for r in us.values())):.1f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["tokens", "subset", "run", "judge", "table"]); ap.add_argument("--which", default="B,A,C,Dold")
    a = ap.parse_args()
    {"tokens": cmd_tokens, "subset": make_subset, "run": cmd_run, "judge": lambda: cmd_judge(a.which.split(",")), "table": cmd_table}[a.cmd]()
