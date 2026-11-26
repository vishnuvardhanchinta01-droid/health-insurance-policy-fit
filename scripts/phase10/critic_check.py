#!/usr/bin/env python3
"""Critic check on TUNE answers (never the final set). New file; nothing frozen is touched.
  (1) false rejections: the critic reads 25 tune answers of the default path R1 that the Haiku judge called "correct" (round-robin over the four policies, by qid).
      A correct answer should pass; every rejection is a false rejection. These are ORIGINAL verified answers (chunk-id refs), not rewrites: the rewrite is tried on the 6 demos only.
  (2) detection (small, extra): 10 of those answers get one error the Verifier cannot see (5 dropped negations, 5 added unsupported sentences with no figure); the critic should reject them.
  --dry  counts the calls and shows the selection, spends nothing.        Output: eval/phase10/critic_check.csv, critic_check.md
"""
import argparse, csv, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "scripts" / "llm"))
import client
from app.common import chunks, passage_dict
from app.critic import critic_check
from verifier import CITE, check_answer

OUT = ROOT / "eval/phase10"
N = 25
EXTRA = " The insurer also pays for this treatment at any hospital abroad without prior approval."
NEG = re.compile(r"\b(not|only|unless|never)\b ", re.I)


def pick():
    ans = {r["qid"]: r for r in csv.DictReader(open(OUT / "tune_answers.csv", encoding="utf-8")) if r["run"] == "tune_R1"}
    jud = {r["qid"]: r for r in csv.DictReader(open(OUT / "judgements_tune.csv", encoding="utf-8")) if r["run"] == "g_haiku_tune_R1"}
    ok = [q for q in sorted(ans) if jud[q]["verdict"] == "correct" and ans[q]["abstained"] != "True" and ans[q]["refused"] != "True"]
    by = {}
    for q in ok:
        by.setdefault(jud[q]["policy_id"], []).append(q)
    chosen = []
    while len(chosen) < N and any(by.values()):
        for p in sorted(by):
            if by[p] and len(chosen) < N:
                chosen.append(by[p].pop(0))
    return [(ans[q], jud[q]["policy_id"]) for q in chosen]


def evidence(row):
    cited = [c for c in dict.fromkeys(CITE.findall(row["answer"])) if c in row["retrieved_ids"].split(";")]
    return passage_dict(cited)


def injected(row, i):
    """('negation', text) or ('unsupported', text) or None. Only a change the Verifier passes counts, so the critic is the only possible catcher."""
    a = row["answer"]
    first = a.split("\n")[0]
    cands = []
    m = NEG.search(first)
    if m and m.group(1).lower() == "not":
        cands.append(("negation", a.replace(first, first[:m.start()] + first[m.end():], 1)))
    cands.append(("unsupported", a.rstrip() + EXTRA))
    return cands


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--dry", action="store_true"); a = ap.parse_args()
    client.set_run("critic_check")
    sel = pick()
    rows, inj_neg, inj_uns = [], 0, 0
    for row, pol in sel:
        ev = evidence(row)
        rows.append(dict(qid=row["qid"], policy=pol, case="original", text=row["answer"], ev=ev, question=row["question"]))
    for row, pol in sel:
        for kind, text in injected(row, 0):
            if (kind == "negation" and inj_neg < 5) or (kind == "unsupported" and inj_uns < 5 and inj_neg + inj_uns < 10):
                if check_answer(text, passage_dict(row["retrieved_ids"].split(";")), None, question=row["question"])["ok"]:
                    rows.append(dict(qid=row["qid"], policy=pol, case="inject_" + kind, text=text, ev=evidence(row), question=row["question"]))
                    inj_neg += kind == "negation"; inj_uns += kind == "unsupported"
                    break
    print(f"selected {len(sel)} answers; injected {inj_neg} negation + {inj_uns} unsupported (all pass the Verifier); critic calls needed: {len(rows)}", flush=True)
    if a.dry:
        return
    done = {}
    for r in rows:
        try:
            c = critic_check(r["question"], r["text"], r["ev"])
        except client.BudgetReached:
            print("BUDGET REACHED", flush=True); break
        r["critic_ok"], r["error"] = c["ok"], c["error"] or ""
        r["problems"] = " | ".join(f"{p['kind']}: {p['why']}" for p in c["problems"])
        print(r["qid"], r["case"], "pass" if c["ok"] else ("ERROR" if c["error"] else "reject"), flush=True)
    res = [r for r in rows if "critic_ok" in r]
    with open(OUT / "critic_check.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["qid", "policy", "case", "critic_ok", "error", "problems", "answer_text"])
        for r in res:
            w.writerow([r["qid"], r["policy"], r["case"], r["critic_ok"], r["error"], r["problems"], r["text"]])
    o = [r for r in res if r["case"] == "original"]
    fr = [r for r in o if not r["critic_ok"] and not r["error"]]
    err = [r for r in res if r["error"]]
    L = [f"# Critic check (tune split, R1 answers judged correct by Haiku)", "",
         f"- False rejections: {len(fr)} of {len(o)} correct original answers rejected" + (f" ({', '.join(r['qid'] for r in fr)})" if fr else "") + f"; call errors: {len(err)}."]
    for kind in ("negation", "unsupported"):
        k = [r for r in res if r["case"] == "inject_" + kind]
        L.append(f"- Detection, injected {kind}: {sum(not r['critic_ok'] and not r['error'] for r in k)} of {len(k)} rejected (the Verifier passes all of them).")
    L += ["", "Caveats: n is small, the judge and the critic are both Haiku-family, the 25 answers are originals (not rewrites), and the injected errors are blunt. Read the numbers as a smoke test, not a rate.", ""]
    for r in fr:
        L.append(f"- rejected {r['qid']}: {r['problems']}")
    (OUT / "critic_check.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
