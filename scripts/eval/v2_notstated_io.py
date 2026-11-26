#!/usr/bin/env python3
"""v2 Step 3 (c): absence check inputs for the 12 not-stated questions.
For each question: BM25 top-10 passages over the WHOLE policy (plain text variant, parents de-duplicated, full parent text) and a grep of the key terms over
every chunk of the policy (wording AND cis). A fresh agent then reads the 10 chunks (+ grep hits) and says whether the answer is present anywhere.
  make -> data/agent_io/v2_notstated/CHK-<NB>.md (question + 10 chunks + grep hits)
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "retrieval"))
sys.path.insert(0, str(ROOT / "scripts" / "eval"))
from search import Config, Searcher  # noqa: E402
import v2_writer_io as W  # noqa: E402

D = ROOT / "data/agent_io/v2_notstated"


def main():
    sel = json.load(open(D / "selected.json"))
    nbs = {n["neighbourhood_id"]: n for n in W.load()}
    s = Searcher(dense=False)
    allchunks = {}
    for pol in nbs and {n["policy_id"] for n in nbs.values()}:
        for suffix in ("", "_cis"):
            for line in open(ROOT / "data/parsed/chunks" / f"{pol}{suffix}.jsonl"):
                c = json.loads(line)
                allchunks[c["chunk_id"]] = c
    rows = []
    only = sys.argv[1:]            # optional: only these neighbourhood ids (used for the replacement questions)
    for nbid in sel:
        if only and nbid not in only:
            continue
        nb = nbs[nbid]
        p = D / f"{nbid}.out2.json"
        if not p.exists():
            p = D / f"{nbid}.out.json"
        out = json.load(open(p))
        q, terms, pol = out["question"], [t.lower() for t in out["key_terms"]], nb["policy_id"]
        ranked = s.search(q, pol, Config("bm25"), k=10)
        run = max(W.longest_run(q, c["text"]) for c in nb["chunks"])
        hits = []
        for cid, c in allchunks.items():
            if c["policy_id"] != pol:
                continue
            low = re.sub(r"\s+", " ", c["text"].lower())
            for t in terms:
                if t in low:
                    i = low.index(t)
                    hits.append((cid.split(":", 1)[1], t, low[max(0, i - 80):i + 80]))
        body = [f"# Question {nbid}", f"QUESTION: {q}", "", "## Top-10 retrieved chunks (BM25 over the whole policy)"]
        for i, cid in enumerate(ranked, 1):
            body += [f"[C{i}]", allchunks[cid]["text"].strip(), ""]
        body += ["## Exact-term search hits over every chunk of this policy (wording and cis) for: " + ", ".join(terms)]
        body += [f"- [{c}] term '{t}': ...{ctx}..." for c, t, ctx in hits[:25]] or ["- (no chunk contains any of these terms)"]
        (D / f"CHK-{nbid}.md").write_text("\n".join(body) + "\n")
        rows.append((nbid, pol, q, terms, run, len(hits), out["why_absent"]))
    for r in rows:
        print(r[0], "| run", r[4], "| grep hits", r[5], "|", r[2], "|", r[3])


if __name__ == "__main__":
    main()
