#!/usr/bin/env python3
"""Round 2 step 6: draft table, blind checker batches, absence-check inputs, final question table.
  draft          -> eval/round2/final_draft.csv (answerable questions from the writer outputs)
  checker-prep   -> data/agent_io/round2/final_checker/cA_NN.json (questions + neighbourhood only) and cB_NN.json (expected answers; read AFTER the own answers are written)
  checker-merge  -> eval/round2/final_checker.csv from cout_NN.json
  ns-prep        -> data/agent_io/round2/final_ns/CHK-<id>.md (BM25 top-10 + exact-term hits over the whole policy, wording and cis)
"""
import csv, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).parent.parent / "eval")); sys.path.insert(0, str(Path(__file__).parent.parent / "retrieval"))
from r2common import *
import final_io as F

W, C, N = IO / "final_writer", IO / "final_checker", IO / "final_ns"
DRAFT = R2 / "final_draft.csv"
COLS = ["qid", "policy_id", "ocr", "split", "neighbourhood_id", "question", "style", "type", "difficulty", "expected_answer", "support_ids", "needs_multi", "calc"]


def outs():
    for nid in F.nbs():
        p = W / f"{nid}.out2.json"
        if not p.exists():
            p = W / f"{nid}.out.json"
        yield nid, json.load(open(p))


def draft():
    nbs = F.nbs(); rows = []
    for nid, o in outs():
        nb = nbs[nid]; base = nid.replace("NF-", "final-")
        for tag, key in (("q1", "q1"), ("q2", "q2"), ("h", "hard")):
            q = o.get(key)
            if not q:
                continue
            rows.append(dict(qid=f"{base}-{tag}", policy_id=nb["policy_id"], ocr=nb["ocr"], split="final", neighbourhood_id=nid, question=q["question"], style=q.get("style", "hard"),
                             type="answerable", difficulty=q["difficulty"], expected_answer=q["expected_answer"], support_ids=";".join(q["support_ids"]), needs_multi=bool(q["needs_multi"]), calc=q.get("calc", "")))
    with open(DRAFT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS); w.writeheader(); w.writerows(rows)
    print(len(rows), "draft answerable questions")


INSTR_A = """You check evaluation questions about health-insurance policies. File A (this file) gives, per item, a QUESTION and the NEIGHBOURHOOD (the policy text). Use only these items.
STEP 1: for every item write YOUR OWN answer from the neighbourhood alone (1 to 4 sentences, with figures and conditions; for a calculation show the arithmetic), or "NOT ANSWERABLE" if the neighbourhood does not let you answer.
Write STEP 1 to the file path given in your task (cout_NN.json) as {"<id>": {"own_answer": "..."}, ...} BEFORE you open file B. Only then read file B and do STEP 2.
"""
INSTR_B = """STEP 2 (file B, read only after your own answers are saved). For each id you now get the EXPECTED answer written by the question writer. Add to each entry of your output file:
 "answerable": "yes|partly|no"  (could the question be answered from the neighbourhood alone)
 "match": "yes|partly|no"  (does your own answer agree with the expected answer on every material fact)
 "natural": 1-5, "self_contained": 1-5  (would a real customer ask it; does it make sense without any document)
 "numeric_ok": "yes|no|na"  (for a question that needs a calculation: does the expected answer's arithmetic follow from figures stated in the text; otherwise na)
 "note": one short sentence
Final file shape: {"<id>": {"own_answer": "...", "answerable": ..., "match": ..., "natural": n, "self_contained": n, "numeric_ok": ..., "note": "..."}, ...}
"""


def checker_prep():
    nbs = F.nbs(); rows = list(csv.DictReader(open(DRAFT))); per = 12
    mapping = {}
    for b in range(0, len(rows), per):
        n = b // per + 1; A, B = {}, {}
        for j, r in enumerate(rows[b:b + per], 1):
            iid = f"C{n:02d}-{j:02d}"
            A[iid] = dict(question=r["question"], neighbourhood=nb_text(nbs[r["neighbourhood_id"]]))
            B[iid] = dict(expected_answer=r["expected_answer"], needs_calculation=r["difficulty"] == "numeric")
            mapping[iid] = dict(qid=r["qid"], batch=n)
        json.dump(dict(instructions=INSTR_A, items=A), open(C / f"cA_{n:02d}.json", "w"), indent=1, ensure_ascii=False)
        json.dump(dict(instructions=INSTR_B, items=B), open(C / f"cB_{n:02d}.json", "w"), indent=1, ensure_ascii=False)
    json.dump(mapping, open(C / "cmap.json", "w"), indent=1)
    print(len(rows), "items in", len(range(0, len(rows), per)), "checker batches")


def checker_merge():
    mp = json.load(open(C / "cmap.json")); rows = []
    for iid, m in mp.items():
        p = C / f"cout_{m['batch']:02d}.json"
        if p.exists() and iid in json.load(open(p)):
            v = json.load(open(p))[iid]
            rows.append(dict(qid=m["qid"], **{k: v.get(k, "") for k in ("answerable", "match", "natural", "self_contained", "numeric_ok", "note", "own_answer")}))
    with open(R2 / "final_checker.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    from collections import Counter
    print(len(rows), Counter((r["answerable"], r["match"]) for r in rows), "numeric_ok no:", [r["qid"] for r in rows if r["numeric_ok"] == "no"])


def ns_prep():
    from search import Config, Searcher
    nbs = F.nbs(); s = Searcher(dense=False); allc = {}
    for pol in POLICIES:
        for suf in ("", "_cis"):
            p = ROOT / "data/parsed/chunks" / f"{pol}{suf}.jsonl"
            if p.exists():
                for line in open(p):
                    c = json.loads(line); allc[c["chunk_id"]] = c
    items = [(nid, o) for nid, o in outs()]
    if len(sys.argv) > 2 and sys.argv[2] == "repl":        # replacement near-miss questions (NS2-<nb>.out.json): same checks, ids NS2-<nb>
        items = [("NS2-" + p.name[4:-9], {"not_stated": json.load(open(p))}) for p in sorted(W.glob("NS2-*.out.json"))]
        for nid, o in items:
            nbs[nid] = nbs["NF-" + nid.split("NF-")[1]]
    for nid, o in items:
        ns = o.get("not_stated")
        if not ns:
            continue
        q, terms, pol = ns["question"], [t.lower() for t in ns["key_terms"]], nbs[nid]["policy_id"]
        ranked = s.search(q, pol, Config("bm25"), k=10); hits = []
        for cid, c in allc.items():
            if c["policy_id"] != pol:
                continue
            low = re.sub(r"\s+", " ", c["text"].lower())
            for t in terms:
                if t in low:
                    i = low.index(t); hits.append((cid.split(":", 1)[1], t, low[max(0, i - 80):i + 80]))
        body = [f"# Question {nid}", f"QUESTION: {q}", "", "## Top-10 retrieved chunks (BM25 over the whole policy)"]
        for i, cid in enumerate(ranked, 1):
            body += [f"[C{i}]", allc[cid]["text"].strip(), ""]
        body += ["## Exact-term search hits over every chunk of this policy (wording and cis) for: " + ", ".join(terms)]
        body += [f"- [{c}] term '{t}': ...{ctx}..." for c, t, ctx in hits[:25]] or ["- (no chunk contains any of these terms)"]
        (N / f"CHK-{nid}.md").write_text("\n".join(body) + "\n")
        print(nid, "| grep hits", len(hits), "|", q, "|", terms)


if __name__ == "__main__":
    {"draft": draft, "checker-prep": checker_prep, "checker-merge": checker_merge, "ns-prep": ns_prep}[sys.argv[1]]()
