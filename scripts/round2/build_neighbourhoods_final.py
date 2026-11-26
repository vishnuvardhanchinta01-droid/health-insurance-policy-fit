#!/usr/bin/env python3
"""Round 2 step 6: 24 fresh neighbourhoods for the final test (6 per policy), same builder rules as eval v2 (anchor, content-edge targets, parent, siblings,
adjacent chunks, cap 8, document order). Anchors: fixed seed 2026, one per kind: benefit, waiting_or_limit, exclusion, definition, claim_procedure, condition_or_table.
Every neighbourhood is chunk-disjoint from all of eval/neighbourhoods_v2.jsonl and from each other. Output eval/neighbourhoods_v2_final.jsonl."""
import csv, json, random, re, sys
from collections import defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts/eval"))
from build_questions_v1_candidates import section_type

POLICIES = ["tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire"]
SHORT = {"tata_medicare_plus": "tata", "care_classic": "care", "niva_reassure": "reassure", "niva_aspire": "aspire"}
KINDS = ["benefit", "waiting_or_limit", "exclusion", "definition", "claim_procedure", "condition_or_table"]
SEED, MIN_WORDS, CAP = 2026, 25, 8
CONTENT = {"clause", "definition", "section_definition", "excl_code", "annexure"}
LIMIT_RE = re.compile(r"waiting period|sub-?limit|co-?pay|deductible|per cent|\bcapped\b|upto|up to|maximum", re.I)


def short(c):
    return c.split(":", 2)[2]


def kind_of(c):
    st = section_type(c["chunk_id"])
    if st is None:
        return None
    ks = set()
    if st == "benefit":
        ks.add("benefit")
        if LIMIT_RE.search(c["title"] + " " + c["text"][:400]) and ("waiting" in c["text"].lower() or "limit" in c["text"].lower()):
            ks.add("waiting_or_limit")
    if st == "exclusion" and "waiting" not in c["title"].lower():
        ks.add("exclusion")
    if "waiting" in c["title"].lower() or (st in ("general_terms", "exclusion") and "waiting period" in c["text"][:300].lower()):
        ks.add("waiting_or_limit")
    if st == "definition":
        ks.add("definition")
    if st == "claims":
        ks.add("claim_procedure")
    if st == "general_terms" or c["chunk_type"] == "table":
        ks.add("condition_or_table")
    return ks


def main():
    order, chunks, pos = {}, {}, {}
    for pol in POLICIES:
        order[pol] = []
        for line in open(ROOT / "data/parsed/chunks" / f"{pol}.jsonl"):
            c = json.loads(line)
            if ":wording:" in c["chunk_id"]:
                chunks[c["chunk_id"]] = c; pos[c["chunk_id"]] = len(order[pol]); order[pol].append(c["chunk_id"])
    parents, quality = set(), defaultdict(set)
    for l in open(ROOT / "data/parsed/passages.jsonl"):
        p = json.loads(l); parents.add(p["parent_chunk_id"]); quality[p["parent_chunk_id"]].add(p["text_quality"])
    edges = defaultdict(list)
    for e in csv.DictReader(open(ROOT / "data/parsed/xref_edges.csv")):
        if e["dst_chunk"] in chunks and e["ref_type"] in CONTENT and e["dst_chunk"] not in edges[e["src_chunk"]]:
            edges[e["src_chunk"]].append(e["dst_chunk"])
    pieces_of = defaultdict(list)
    for cid in chunks:
        pieces_of[cid.split("~")[0]].append(cid)

    def neighbourhood(a):
        pol = chunks[a]["policy_id"]; got = [a]

        def add(ids):
            for i in ids:
                if i in chunks and i not in got and chunks[i]["policy_id"] == pol and chunks[i]["text"].strip():
                    got.append(i)
        pieces = pieces_of[a.split("~")[0]]
        add([d for s in [a] + sorted(pieces, key=lambda x: abs(pos[x] - pos[a])) for d in edges.get(s, [])])
        clause = a.split("~")[0]
        add([clause] if clause != a else [])
        add(sorted(pieces, key=lambda x: abs(pos[x] - pos[a])))
        sp = chunks[a]["section_path"][:-1]
        for j in (pos[a] - 1, pos[a] + 1):
            if 0 <= j < len(order[pol]) and chunks[order[pol][j]]["section_path"][:-1] == sp:
                add([order[pol][j]])
        return sorted(got[:CAP], key=lambda x: pos[x])

    old = set()
    for l in open(ROOT / "eval/neighbourhoods_v2.jsonl"):
        n = json.loads(l)
        old |= {f"{n['policy_id']}:wording:{c}" for c in n["chunk_ids"]}
    rng = random.Random(SEED); used = set(old); rows = []
    for pol in POLICIES:
        for k, kind in enumerate(KINDS, 1):
            done = False
            for mw, mc in ((MIN_WORDS, 2), (12, 2)):          # relax only when a kind has no candidate left (reported)
                cands = [cid for cid in order[pol] if cid in parents and chunks[cid]["n_words"] >= mw and chunks[cid]["text"].strip()
                         and "truncated_source" not in quality[cid] and kind in (kind_of(chunks[cid]) or set())]
                rng.shuffle(cands)
                for a in cands:
                    ids = neighbourhood(a)
                    if not (set(ids) & used) and mc <= len(ids):
                        used |= set(ids)
                        rows.append(dict(neighbourhood_id=f"NF-{SHORT[pol]}-{k:02d}", policy_id=pol, ocr=pol == "tata_medicare_plus", category=kind, anchor=short(a),
                                         chunk_ids=[short(i) for i in ids], total_words=sum(chunks[i]["n_words"] for i in ids), split="final", n_chunks=len(ids),
                                         chunks=[dict(id=short(i), title=chunks[i]["title"], page=chunks[i]["page_start"], text_quality=chunks[i]["text_quality"], text=chunks[i]["text"].strip()) for i in ids]))
                        done = True
                        if (mw, mc) != (MIN_WORDS, 2):
                            print("relaxed", pol, kind, mw, mc)
                        break
                if done:
                    break
            if not done:
                print("NO anchor for", pol, kind)
        # fill the missing slots with extra anchors of other kinds (reported), so each policy still has up to 6
        extra = [KINDS[1], KINDS[2], KINDS[5], KINDS[0], KINDS[3]]
        while sum(r["policy_id"] == pol for r in rows) < 6 and extra:
            kind = extra.pop(0)
            cands = [cid for cid in order[pol] if cid in parents and chunks[cid]["n_words"] >= MIN_WORDS and chunks[cid]["text"].strip()
                     and "truncated_source" not in quality[cid] and kind in (kind_of(chunks[cid]) or set())]
            rng.shuffle(cands)
            for a in cands:
                ids = neighbourhood(a)
                if not (set(ids) & used) and len(ids) >= 2 and re.search(r'[.]|Excl', short(a)) and sum(chunks[i]["n_words"] for i in ids) >= 60:
                    used |= set(ids)
                    n = 7 + sum(str(r["category"]).endswith("(extra)") and r["policy_id"] == pol for r in rows)
                    rows.append(dict(neighbourhood_id=f"NF-{SHORT[pol]}-{n:02d}", policy_id=pol, ocr=pol == "tata_medicare_plus", category=kind + " (extra)", anchor=short(a),
                                     chunk_ids=[short(i) for i in ids], total_words=sum(chunks[i]["n_words"] for i in ids), split="final", n_chunks=len(ids),
                                     chunks=[dict(id=short(i), title=chunks[i]["title"], page=chunks[i]["page_start"], text_quality=chunks[i]["text_quality"], text=chunks[i]["text"].strip()) for i in ids]))
                    print("extra anchor", pol, kind)
                    break
    allids = [(r["policy_id"], c) for r in rows for c in r["chunk_ids"]]
    assert len(allids) == len(set(allids)), "overlap inside final"
    assert not ({f"{p}:wording:{c}" for p, c in allids} & old), "overlap with v2"
    with open(ROOT / "eval/neighbourhoods_v2_final.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    from collections import Counter
    print(len(rows), "neighbourhoods;", dict(Counter(r["policy_id"] for r in rows)), "| chunks per nb", sorted(r["n_chunks"] for r in rows), "| words max", max(r["total_words"] for r in rows))
    print(dict(Counter(r["category"] for r in rows)))

main()
