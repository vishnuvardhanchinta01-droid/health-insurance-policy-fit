#!/usr/bin/env python3
"""v2 Step 3 (d)/(e): assemble eval/questions_v2.csv, eval/questions_v2_rejected.csv and eval/sanity_v2_15.csv from the agent outputs.

Answerable questions: 2 per neighbourhood. Final version = the first writer version if the checker accepted it; if the checker rejected it, the ONE rewrite
(data/agent_io/v2_regen/<NB>.regen.json) if it passes the mechanical rules and the second checker pass; otherwise the question is dropped.
Reject rule (first and second pass): answerable != yes, natural <= 3, self_contained <= 3, or answers_match != yes. (support_ids_ok is recorded, not a reject reason.)
Not-stated questions: 3 per policy; dropped when the absence checker says the answer is present ("yes"), or when I judged the answer arguably present (listed in DROP_NS).
Run: .venv/bin/python scripts/eval/build_questions_v2.py
"""
import csv
import json
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "eval"))
sys.path.insert(0, str(ROOT / "scripts" / "retrieval"))
import v2_writer_io as W  # noqa: E402
import v2_checker_io as C  # noqa: E402

R = ROOT / "data/agent_io/v2_regen"
NS = ROOT / "data/agent_io/v2_notstated"
DROP_NS = {"NB-care-11": "first version: a 30-day claim-document deadline exists (answer arguably present); replaced"}
POLS = ["tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire"]
SHORT = {"tata_medicare_plus": "tata", "care_classic": "care", "niva_reassure": "reassure", "niva_aspire": "aspire"}


def reasons(r):
    why = []
    if r["answerable"] != "yes":
        why.append(f"answerable={r['answerable']}")
    if r["natural"] <= 3:
        why.append(f"natural={r['natural']}")
    if r["self_contained"] <= 3:
        why.append(f"self_contained={r['self_contained']}")
    if r["answers_match"] != "yes":
        why.append("answers_match=no")
    return why


def main():
    rows, rejected = [], []
    per = {}
    for nb in W.load():
        k = per[nb["policy_id"]] = per.get(nb["policy_id"], 0) + 1
        nbid = nb["neighbourhood_id"]
        first = {r["q"]: r for r in json.load(open(C.CK / f"{nbid}.out.json"))["results"]}
        orig = C.writer_out(nbid)
        regen = None
        if (R / f"{nbid}.regen.json").exists():
            regen = {q["q"]: q for q in json.load(open(R / f"{nbid}.regen.json"))["questions"]}
        second = {}
        if (R / f"{nbid}.rout.json").exists():
            second = {r["q"]: r for r in json.load(open(R / f"{nbid}.rout.json"))["results"]}
        for qn in (1, 2):
            f = first[qn]
            w = orig["questions"][qn - 1]
            why = reasons(f)
            version, scores, attempt = w, f, 1
            if why:
                rejected.append(dict(neighbourhood_id=nbid, q=qn, attempt=1, question=w["question"], reasons="; ".join(why), checker_note=f.get("note", "")))
                if not regen or qn not in regen:
                    continue
                q2 = {k2: v for k2, v in regen[qn].items() if k2 != "q"}
                mech = [x for x in W.violations(nb, {"questions": [q2 if i == qn else orig["questions"][i - 1] for i in (1, 2)]}, k) if x.startswith(f"Q{qn}")]
                if mech:
                    rejected.append(dict(neighbourhood_id=nbid, q=qn, attempt=2, question=q2["question"], reasons="mechanical: " + "; ".join(mech), checker_note=""))
                    continue
                s = second.get(qn)
                if not s:
                    rejected.append(dict(neighbourhood_id=nbid, q=qn, attempt=2, question=q2["question"], reasons="no second checker result", checker_note=""))
                    continue
                why2 = reasons(s)
                if why2:
                    rejected.append(dict(neighbourhood_id=nbid, q=qn, attempt=2, question=q2["question"], reasons="; ".join(why2), checker_note=s.get("note", "")))
                    continue
                version, scores, attempt = q2, s, 2
            rows.append(dict(qid=f"{nbid[3:]}-q{qn}", policy_id=nb["policy_id"], ocr=nb["ocr"], split=nb["split"], neighbourhood_id=nbid, question=version["question"],
                             style=version["style"], type="answerable", expected_answer=version["expected_answer"], support_ids=";".join(version["support_ids"]),
                             needs_multi=bool(version["needs_multi"]),
                             checker_scores=json.dumps(dict(attempt=attempt, answerable=scores["answerable"], natural=scores["natural"], self_contained=scores["self_contained"],
                                                            answers_match=scores["answers_match"], support_ids_ok=scores["support_ids_ok"]))))
    # ---- not stated
    absence = {}
    for p in NS.glob("absence_*.json"):
        for r in json.load(open(p)):
            absence.setdefault(r["neighbourhood_id"], []).append((p.name, r))
    nbs = {n["neighbourhood_id"]: n for n in W.load()}
    sel = json.load(open(NS / "selected.json"))
    for nbid in sel:
        nb = nbs[nbid]
        use2 = (NS / f"{nbid}.out2.json").exists()
        out = json.load(open(NS / (f"{nbid}.out2.json" if use2 else f"{nbid}.out.json")))
        verdict = [r for fname, r in absence[nbid] if (fname == "absence_repl.json") == use2][0]
        if use2:   # the first version of this question was dropped; keep it in the rejected file
            o1 = json.load(open(NS / f"{nbid}.out.json"))
            v1 = [r for fname, r in absence[nbid] if fname != "absence_repl.json"][0]
            rejected.append(dict(neighbourhood_id=nbid, q="ns", attempt=1, question=o1["question"],
                                 reasons=DROP_NS.get(nbid, "absence check: answer present (" + v1.get("evidence", "")[:80] + ")"), checker_note=v1.get("note", "")))
        why = None
        if nbid in DROP_NS and not use2:
            why = DROP_NS[nbid]
        elif verdict["answer_present"] == "yes":
            why = "absence check: answer present (" + verdict.get("evidence", "")[:80] + ")"
        if why:
            rejected.append(dict(neighbourhood_id=nbid, q="ns", attempt=1, question=out["question"], reasons=why, checker_note=verdict.get("note", "")))
            continue
        rows.append(dict(qid=f"ns-{nbid[3:]}", policy_id=nb["policy_id"], ocr=nb["ocr"], split=nb["split"], neighbourhood_id=nbid, question=out["question"],
                         style="plain", type="not_stated", expected_answer="not stated in the documents", support_ids="", needs_multi=False,
                         checker_scores=json.dumps(dict(attempt=2 if use2 else 1, absence=verdict["answer_present"], key_terms=out["key_terms"]))))
    cols = ["qid", "policy_id", "ocr", "split", "neighbourhood_id", "question", "style", "type", "expected_answer", "support_ids", "needs_multi", "checker_scores"]
    with open(ROOT / "eval/questions_v2.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    with open(ROOT / "eval/questions_v2_rejected.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["neighbourhood_id", "q", "attempt", "question", "reasons", "checker_note"])
        w.writeheader()
        w.writerows(rejected)
    ans = [r for r in rows if r["type"] == "answerable"]
    ns = [r for r in rows if r["type"] == "not_stated"]
    print("rows", len(rows), "| answerable", len(ans), "| not_stated", len(ns), "| rejected rows", len(rejected))
    for key in ("policy_id", "split", "style", "type", "needs_multi", "ocr"):
        print(key, dict(Counter(r[key] for r in rows)))
    print("policy x type", dict(Counter((SHORT[r["policy_id"]], r["type"]) for r in rows)))
    print("rejected: first-pass", sum(r["attempt"] == 1 and r["q"] != "ns" for r in rejected), "second-pass", sum(r["attempt"] == 2 for r in rejected), "not-stated dropped", sum(r["q"] == "ns" for r in rejected))
    multi_nb = {}
    for r in ans:
        multi_nb.setdefault(r["neighbourhood_id"], False)
        multi_nb[r["neighbourhood_id"]] |= r["needs_multi"] is True
    print("neighbourhoods with a needs_multi question:", sum(multi_nb.values()), "of", len(multi_nb))


if __name__ == "__main__":
    main()
