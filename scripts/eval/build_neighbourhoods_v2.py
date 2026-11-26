#!/usr/bin/env python3
"""v2 Step 2: section neighbourhoods = the gold unit of eval v2.  Output eval/neighbourhoods_v2.jsonl (+ data/eval/neighbourhoods_v2_summary.csv).

Anchors: 12 per policy from the parent chunks of data/parsed/passages.jsonl (seed 42), stratified:
  definition 2, benefit 4, exclusion 2 (waiting-period chunks excluded here), claims 2, general terms or waiting period 2.
  Excluded: text_quality truncated_source, empty text, fewer than 25 words, annexure / front-matter chunks. Anchors are at least MIN_GAP chunks apart
  in document order and from different clauses, so two anchors rarely share a neighbourhood.
Neighbourhood, in this priority, capped at 8 chunks, then listed in document order:
  1 the anchor
  2 chunks linked from the anchor or from the other pieces of its clause by resolved content-carrying xref edges
    (clause, definition, section_definition, excl_code, annexure; only when the target exists in the corpus)
  3 the parent chunk (the chunk of the clause heading, when the clause has one of its own)
  4 the other pieces of the same clause, nearest first
  5 the adjacent chunks before and after the anchor inside the same section (up to 2)
Split: anchors whose neighbourhoods share any chunk form one connected component; a component goes wholly to tune or held_out
(about 60/40 per policy, subset-sum, seed 42). The script prints and asserts that no chunk id sits in both splits.
Run: .venv/bin/python scripts/eval/build_neighbourhoods_v2.py
"""
import csv
import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "eval"))
from build_questions_v1_candidates import section_type  # noqa: E402

POLICIES = ["tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire"]
QUOTA = {"definition": 2, "benefit": 4, "exclusion": 2, "claims": 2, "general_or_waiting": 2}
SEED, MIN_WORDS, CAP, MIN_GAP, TUNE_SHARE = 42, 25, 8, 6, 0.6
CONTENT = {"clause", "definition", "section_definition", "excl_code", "annexure"}


def category(c):
    st = section_type(c["chunk_id"])
    if st is None:
        return None
    if st == "general_terms" or "waiting" in c["title"].lower():
        return "general_or_waiting"
    return st


def short(cid):
    return cid.split(":", 2)[2]


def main():
    order, chunks, doc_pos = {}, {}, {}
    for pol in POLICIES:
        order[pol] = []
        for line in open(ROOT / "data/parsed/chunks" / f"{pol}.jsonl"):
            c = json.loads(line)
            if ":wording:" not in c["chunk_id"]:
                continue
            chunks[c["chunk_id"]] = c
            doc_pos[c["chunk_id"]] = len(order[pol])
            order[pol].append(c["chunk_id"])
    parents = {json.loads(l)["parent_chunk_id"] for l in open(ROOT / "data/parsed/passages.jsonl")}
    quality = {}
    for l in open(ROOT / "data/parsed/passages.jsonl"):
        p = json.loads(l)
        quality.setdefault(p["parent_chunk_id"], set()).add(p["text_quality"])
    edges = defaultdict(list)
    for e in csv.DictReader(open(ROOT / "data/parsed/xref_edges.csv")):
        if e["dst_chunk"] in chunks and e["ref_type"] in CONTENT and e["dst_chunk"] not in edges[e["src_chunk"]]:
            edges[e["src_chunk"]].append(e["dst_chunk"])
    clause_pieces = defaultdict(list)
    for cid in chunks:
        clause_pieces[cid.split("~")[0]].append(cid)

    def neighbourhood(a):
        pol = chunks[a]["policy_id"]
        got = [a]

        def add(ids):
            for i in ids:
                if i in chunks and i not in got and chunks[i]["policy_id"] == pol and chunks[i]["text"].strip():
                    got.append(i)
        pieces = clause_pieces[a.split("~")[0]]
        add([d for s in [a] + sorted(pieces, key=lambda x: abs(doc_pos[x] - doc_pos[a])) for d in edges.get(s, [])])
        clause = a.split("~")[0]
        add([clause] if clause != a else [])                               # the clause's own chunk (the "parent")
        add(sorted(pieces, key=lambda x: abs(doc_pos[x] - doc_pos[a])))
        sp = chunks[a]["section_path"][:-1]
        pos = doc_pos[a]
        for j in (pos - 1, pos + 1):
            if 0 <= j < len(order[pol]) and chunks[order[pol][j]]["section_path"][:-1] == sp:
                add([order[pol][j]])
        return sorted(got[:CAP], key=lambda x: doc_pos[x])

    rng = random.Random(SEED)
    anchors = {}
    for pol in POLICIES:
        pool = defaultdict(list)
        for cid in order[pol]:
            c = chunks[cid]
            cat = category(c)
            if (cid in parents and cat and c["n_words"] >= MIN_WORDS and c["text"].strip() and "truncated_source" not in quality.get(cid, {"x"})
                    and c["chunk_type"] != "table"):
                pool[cat].append(cid)
        chosen = []
        for cat, n in QUOTA.items():
            cand = pool[cat][:]
            rng.shuffle(cand)
            for gap in (MIN_GAP, 3, 1):                      # relax the spacing only when a category has too few candidates
                picked = []
                for cid in cand:
                    if all(abs(doc_pos[cid] - doc_pos[o]) >= gap and cid.split("~")[0] != o.split("~")[0] for o in chosen + picked):
                        picked.append(cid)
                        if len(picked) == n:
                            break
                if len(picked) == n:
                    break
            assert len(picked) == n, (pol, cat, len(picked))
            chosen += picked
        anchors[pol] = chosen

    rows = []
    for pol in POLICIES:
        for k, a in enumerate(anchors[pol], 1):
            ids = neighbourhood(a)
            rows.append(dict(neighbourhood_id=f"NB-{ {'tata_medicare_plus': 'tata', 'care_classic': 'care', 'niva_reassure': 'reassure', 'niva_aspire': 'aspire'}[pol] }-{k:02d}", policy_id=pol, ocr=chunks[a]["text_quality"] == "ocr" or pol == "tata_medicare_plus",
                             category=category(chunks[a]), anchor=a, chunk_ids=ids, total_words=sum(chunks[i]["n_words"] for i in ids)))
    # ---- split
    for pol in POLICIES:
        rs = [r for r in rows if r["policy_id"] == pol]
        parent = list(range(len(rs)))

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        for i in range(len(rs)):
            for j in range(i + 1, len(rs)):
                if set(rs[i]["chunk_ids"]) & set(rs[j]["chunk_ids"]):
                    parent[find(i)] = find(j)
        comps = defaultdict(list)
        for i in range(len(rs)):
            comps[find(i)].append(i)
        groups = list(comps.values())
        rng.shuffle(groups)
        target = round(TUNE_SHARE * len(rs))
        reach = {0: []}
        for gi, g in enumerate(groups):
            for s, chosen in list(reach.items()):
                if s + len(g) not in reach:
                    reach[s + len(g)] = chosen + [gi]
        best = min(reach, key=lambda s: (abs(s - target), s))
        for gi, g in enumerate(groups):
            for i in g:
                rs[i]["split"] = "tune" if gi in reach[best] else "held_out"
        print(f"{pol}: {len(groups)} components, sizes {sorted(len(g) for g in groups)}")
    side = defaultdict(set)
    for r in rows:
        for i in r["chunk_ids"]:
            side[i].add(r["split"])
    both = [i for i, s in side.items() if len(s) > 1]
    assert not both, both
    print("chunk ids in neighbourhoods of BOTH splits:", len(both))
    with open(ROOT / "eval/neighbourhoods_v2.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            out = dict(r, chunk_ids=[short(i) for i in r["chunk_ids"]], anchor=short(r["anchor"]), n_chunks=len(r["chunk_ids"]),
                       chunks=[dict(id=short(i), title=chunks[i]["title"], page=chunks[i]["page_start"], text_quality=chunks[i]["text_quality"], text=chunks[i]["text"].strip()) for i in r["chunk_ids"]])
            f.write(json.dumps(out, ensure_ascii=False) + "\n")
    print("\nper policy: n, split, chunks per neighbourhood (mean/max), words (mean/max)")
    for pol in POLICIES:
        rs = [r for r in rows if r["policy_id"] == pol]
        n = [len(r["chunk_ids"]) for r in rs]
        w = [r["total_words"] for r in rs]
        print(f"  {pol}: {len(rs)}, {dict(Counter(r['split'] for r in rs))}, chunks {sum(n) / len(n):.1f}/{max(n)}, words {sum(w) / len(w):.0f}/{max(w)}, "
              f"categories {dict(Counter(r['category'] for r in rs))}")
    allc = [len(r["chunk_ids"]) for r in rows]
    print("all:", len(rows), "neighbourhoods, chunks mean %.2f max %d; single-chunk neighbourhoods: %d" % (sum(allc) / len(allc), max(allc), sum(c == 1 for c in allc)))


if __name__ == "__main__":
    main()
