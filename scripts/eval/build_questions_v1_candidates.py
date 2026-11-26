#!/usr/bin/env python3
"""questions_v1 (a), step 1: choose 60 anchors (15 per policy, seed 42) stratified by section type, with their evidence sets.

Section type of a chunk (from the first number of its id; per-policy map below): definition, benefit, exclusion, claims, general_terms.
Quota per policy: definition 3, benefit 4, exclusion 3, claims 2, general_terms 3 = 15. In every (policy, type) cell anchors with a CONTENT-CARRYING link are taken first (the graph has few of them),
the rest come from chunks without one.

Evidence set = anchor chunk + targets of its content-carrying edges in data/parsed/xref_edges.csv:
  ref_type clause, definition, section_definition, excl_code, and annexure edges made by the list-piece method.
  NOT used: plain "Section N" pointers and benefit pointers ("the claim must be admissible under B1"): the pilot showed they are
  precondition pointers the answer rarely needs (36% of graph-added chunks were needed, mostly content links).
  Targets need 15+ words, are not whole-section intro chunks and not declared truncated; at most 3 targets.
If the anchor chunk was split into item passages (data/parsed/passages.jsonl) one item passage (15+ words) is the target of the question;
the evidence id stays the parent chunk id.
Anchors of the older pilot (data/eval/evidence_anchors.csv) are not used again (their chunks may be extra evidence).

Run:  .venv/bin/python scripts/eval/build_questions_v1_candidates.py  -> data/eval/questions_v1_anchors.csv
"""
import csv
import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tests" / "phase1"))
from test_excl_items import KNOWN_SOURCE_TRUNCATION  # noqa: E402

POLICIES = ["tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire"]
QUOTA = {"definition": 3, "benefit": 4, "exclusion": 3, "claims": 2, "general_terms": 3}
# first number of the chunk id -> section type
TOP = {
    "tata_medicare_plus": {"1": "definition", "2": "benefit", "3": "exclusion", "4": "general_terms", "5": "claims", "6": "general_terms"},
    "care_classic": {"2": "definition", "3": "benefit", "4": "exclusion", "5": "general_terms", "6": "claims"},
    "niva_reassure": {"3": "definition", "4": "benefit", "5": "benefit", "6": "exclusion", "7": "claims", "8": "general_terms"},
    "niva_aspire": {"2": "definition", "4": "benefit", "5": "exclusion", "6": "general_terms"},
}
CONTENT_EDGES = {"clause", "definition", "section_definition", "excl_code"}
SEED, MIN_ANCHOR, MAX_ANCHOR, MIN_TARGET, MAX_TARGETS = 42, 25, 300, 15, 3


def short(cid):
    return cid.split(":", 2)[2]


def section_type(cid):
    sid = short(cid)
    if cid.startswith("niva_aspire") and sid.split("~")[0] in ("6.1.9", "6.2.4"):
        return "claims"   # Aspire has no claims section of its own: settlement (6.1.9) and the claims clause (6.2.4)
    if sid.startswith(("Annexure", "Front")):
        return None
    return TOP[cid.split(":")[0]].get(re.split(r"[.~]", sid)[0])


def main():
    chunks = {}
    for p in POLICIES:
        for line in open(ROOT / "data" / "parsed" / "chunks" / f"{p}.jsonl"):
            c = json.loads(line)
            chunks[c["chunk_id"]] = c
    passages = defaultdict(list)
    for line in open(ROOT / "data" / "parsed" / "passages.jsonl"):
        p = json.loads(line)
        if p["passage_kind"] == "item" and p["n_words"] >= 15 and p["text_quality"] != "truncated_source":
            passages[p["parent_chunk_id"]].append(p)
    used_before = {r["anchor"] for r in csv.DictReader(open(ROOT / "data" / "eval" / "evidence_anchors.csv"))}  # pilot anchors only
    edges = defaultdict(list)
    for e in csv.DictReader(open(ROOT / "data" / "parsed" / "xref_edges.csv")):
        if e["resolved"] == "yes" and (e["ref_type"] in CONTENT_EDGES or e["method"] == "list_piece"):
            edges[e["src_chunk"]].append(e)

    def targets_of(src):
        out = []
        for e in edges.get(src, []):
            dst = e["dst_chunk"]
            sid = short(dst)
            if re.fullmatch(r"\d+", sid.split("~")[0]) or dst in KNOWN_SOURCE_TRUNCATION or dst in out or dst == src:
                continue
            if sid.startswith("Annexure") and e["method"] != "list_piece":
                continue
            if chunks[dst]["n_words"] < MIN_TARGET:
                continue
            out.append(dst)
        return out[:MAX_TARGETS]

    rng = random.Random(SEED)
    rows = []
    for pol in POLICIES:
        pool = defaultdict(lambda: ([], []))   # type -> (linked, unlinked)
        for cid, c in sorted(chunks.items()):
            if c["policy_id"] != pol or cid in used_before or cid in KNOWN_SOURCE_TRUNCATION:
                continue
            t = section_type(cid)
            if not t or not (MIN_ANCHOR <= c["n_words"] <= MAX_ANCHOR):
                continue
            tg = targets_of(cid)
            pool[t][0 if tg else 1].append((cid, tg))
        for t, quota in QUOTA.items():
            linked, unlinked = pool[t]
            want_linked = min(len(linked), quota)   # the graph has few content links: take every linked anchor available
            pick = rng.sample(linked, want_linked)
            rest = [x for x in unlinked if x not in pick]
            pick += rng.sample(rest, min(len(rest), quota - len(pick)))
            if len(pick) < quota:   # not enough unlinked: fill from the remaining linked ones
                more = [x for x in linked if x not in pick]
                pick += rng.sample(more, min(len(more), quota - len(pick)))
            for cid, tg in pick:
                ps = passages.get(cid)
                target = rng.choice(ps)["passage_id"] if ps else ""
                rows.append({"policy_id": pol, "section_type": t, "anchor": cid, "target_passage": target,
                             "extra_evidence": ";".join(tg), "n_words_anchor": chunks[cid]["n_words"], "text_quality": chunks[cid]["text_quality"]})
        print(pol, "pool (linked/unlinked):", {t: (len(v[0]), len(v[1])) for t, v in pool.items()})
    rows.sort(key=lambda r: (POLICIES.index(r["policy_id"]), list(QUOTA).index(r["section_type"]), r["anchor"]))
    for i, r in enumerate(rows, 1):
        r["qid"] = f"Q{i:02d}"
    with open(ROOT / "data" / "eval" / "questions_v1_anchors.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["qid", "policy_id", "section_type", "anchor", "target_passage", "extra_evidence", "n_words_anchor", "text_quality"])
        w.writeheader()
        w.writerows(rows)
    print(len(rows), "anchors;", dict(Counter(r["policy_id"] for r in rows)), "| with extra evidence:", sum(bool(r["extra_evidence"]) for r in rows),
          "| item-passage targets:", sum(bool(r["target_passage"]) for r in rows))


if __name__ == "__main__":
    main()
