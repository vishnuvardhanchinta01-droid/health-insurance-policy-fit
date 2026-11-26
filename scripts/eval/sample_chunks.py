#!/usr/bin/env python3
"""Pilot sampler: picks 30 wording chunks (seed 42) and fixes the tune / held-out split BEFORE any question exists.

Why a quota sample and not a pure random one: the pilot has to hit every kind of chunk we worry about (flagged,
unflagged, numbers, OCR, split pieces, the four tail-of-item exclusions) and it has to spread over the pages.
How: a seeded random search. Each attempt fills fixed slots (policy x section type, plus the flag types we want),
then the attempt is accepted only if every hard constraint holds; of the accepted attempts the one covering the
most distinct pages wins. Same seed, same sample.

Split: about 60% tune, 40% held-out. The unit that gets a split is a GROUP of chunks, never a single chunk:
  - chunks of the same policy and the same section (first two levels of section_path) stay together,
  - chunks in one cluster of equivalent text (word-trigram Jaccard >= 0.8, across policies and inside a policy)
    stay together, so a clause cannot be in tune for one policy and in held-out for another.
Clusters are computed over the whole corpus and written to data/eval/chunk_clusters.csv for reuse in the full set.

Run:  .venv/bin/python scripts/eval/sample_chunks.py
"""
import csv
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chunk_lint import JACCARD_NEAR_DUP, POLICIES, OUT_DIR, jaccard, load, trigrams  # noqa: E402

SEED = 42
N_ATTEMPTS = 20000
N_VALID_WANTED = 300
TARGET_TUNE = 18  # of 30

# (policy, section type) -> number of chunks; totals: tata 8, care 8, reassure 7, aspire 7 = 30
QUOTA = {
    ("tata_medicare_plus", "definition"): 2, ("tata_medicare_plus", "benefit"): 2, ("tata_medicare_plus", "exclusion"): 1,
    ("tata_medicare_plus", "general"): 2, ("tata_medicare_plus", "claims"): 1,
    ("care_classic", "definition"): 2, ("care_classic", "benefit"): 2, ("care_classic", "exclusion"): 2,
    ("care_classic", "general"): 2,  # Care has no claims section of its own: claims sit under 6. Other Terms
    ("niva_reassure", "definition"): 1, ("niva_reassure", "benefit"): 1, ("niva_reassure", "exclusion"): 3,
    ("niva_reassure", "general"): 1, ("niva_reassure", "claims"): 1,
    ("niva_aspire", "definition"): 2, ("niva_aspire", "benefit"): 1, ("niva_aspire", "exclusion"): 2,
    ("niva_aspire", "general"): 1, ("niva_aspire", "other"): 1,
}
# flagged chunks besides the four tail-of-item ones: 4 + 8 = 12 flagged, 18 unflagged
EXTRA_FLAGS = ["near_dup", "garble", "garble", "ocr_dropout", "too_short", "starts_mid_sentence",
               "ends_mid_sentence", "starts_list_marker"]
MIN_NUMERIC, MIN_OCR_OR_SUSPECT, MIN_SPLIT, MIN_UNFLAGGED_LONG = 6, 5, 3, 4

NUMERIC = re.compile(r"\d+\s*(?:%|per\s*cent|days?|months?|years?|hours?|lakhs?|lacs?|crore)|(?:Rs\.?|INR|₹)\s*[\d,]+", re.I)


def section_type(path0):
    p = path0.lower()
    if p.startswith("annexure"):
        return "other"  # address lists and tables, not clauses, whatever the annexure title says
    if "definition" in p or "defined terms" in p:
        return "definition"
    if "exclusion" in p:
        return "exclusion"
    if "benefit" in p:
        return "benefit"
    if "general terms" in p or "other terms" in p:
        return "general"
    if "claim" in p:
        return "claims"
    return "other"


class UnionFind:
    def __init__(self):
        self.parent = {}

    def find(self, x):
        self.parent.setdefault(x, x)
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a, b):
        self.parent[self.find(a)] = self.find(b)


def build_corpus():
    lint = {r["chunk_id"]: r for r in csv.DictReader(open(OUT_DIR / "chunk_lint.csv"))}
    chunks = {}
    for p in POLICIES:
        for c in load(p):
            r = lint[c["chunk_id"]]
            c["flags"] = [f for f in r["flags"].split(";") if f]
            c["content_flags"] = [f for f in c["flags"] if not f.startswith("tokens_")]
            c["est_tokens"] = int(r["est_tokens"])
            c["sec_type"] = section_type(c["section_path"][0])
            c["has_numbers"] = bool(NUMERIC.search(c["text"]))
            c["n_words"] = len(c["text"].split())
            chunks[c["chunk_id"]] = c
    return chunks


def equivalence(chunks):
    """equivalents[id] = ids with trigram Jaccard >= 0.8 (any policy); cluster[id] = connected component id."""
    ids = list(chunks)
    grams = {i: trigrams(chunks[i]["text"]) for i in ids}
    equivalents = defaultdict(list)
    uf = UnionFind()
    for i in ids:
        uf.find(i)
    for a in range(len(ids)):
        for b in range(a + 1, len(ids)):
            if jaccard(grams[ids[a]], grams[ids[b]]) >= JACCARD_NEAR_DUP:
                equivalents[ids[a]].append(ids[b])
                equivalents[ids[b]].append(ids[a])
                uf.union(ids[a], ids[b])
    roots = {}
    cluster = {}
    for i in ids:
        cluster[i] = roots.setdefault(uf.find(i), f"cl{len(roots):04d}")
    return equivalents, cluster


def attempt(rng, chunks, cluster):
    left = dict(QUOTA)
    chosen = []
    used_clusters = set()

    def take(c):
        left[(c["policy_id"], c["sec_type"])] -= 1
        chosen.append(c["chunk_id"])
        used_clusters.add(cluster[c["chunk_id"]])

    for c in chunks.values():
        if "tail_of_item" in c["flags"]:
            if left.get((c["policy_id"], c["sec_type"]), 0) <= 0:
                return None
            take(c)
    for flag in EXTRA_FLAGS:
        cands = [c for c in chunks.values()
                 if flag in c["flags"] and c["chunk_id"] not in chosen and cluster[c["chunk_id"]] not in used_clusters
                 and left.get((c["policy_id"], c["sec_type"]), 0) > 0]
        if not cands:
            return None
        take(rng.choice(cands))
    for (policy, sec), n in list(left.items()):
        for _ in range(n):
            cands = [c for c in chunks.values()
                     if c["policy_id"] == policy and c["sec_type"] == sec and not c["content_flags"]
                     and c["chunk_id"] not in chosen and cluster[c["chunk_id"]] not in used_clusters]
            if not cands:
                return None
            take(rng.choice(cands))
    return chosen


def valid(chosen, chunks):
    cs = [chunks[i] for i in chosen]
    if sum(c["has_numbers"] for c in cs) < MIN_NUMERIC:
        return False
    if sum(c["text_quality"] in ("ocr", "suspect") for c in cs) < MIN_OCR_OR_SUSPECT:
        return False
    if sum("~" in c["chunk_id"] for c in cs) < MIN_SPLIT:
        return False
    if sum(not c["content_flags"] and c["est_tokens"] > 256 for c in cs) < MIN_UNFLAGGED_LONG:
        return False
    return True


def page_spread(chosen, chunks):
    return len({(chunks[i]["policy_id"], chunks[i]["page_start"]) for i in chosen})


def assign_split(rng, chosen, chunks, cluster):
    uf = UnionFind()
    for i in chosen:
        uf.find(i)
    by_cluster, by_section = {}, {}
    for i in chosen:
        by_cluster.setdefault(cluster[i], []).append(i)
        by_section.setdefault((chunks[i]["policy_id"], tuple(chunks[i]["section_path"][:2])), []).append(i)
    for group in list(by_cluster.values()) + list(by_section.values()):
        for other in group[1:]:
            uf.union(group[0], other)
    comps = defaultdict(list)
    for i in chosen:
        comps[uf.find(i)].append(i)
    groups = list(comps.values())
    rng.shuffle(groups)
    groups.sort(key=len, reverse=True)  # big groups first, so the small ones can fix the balance
    split, n_tune = {}, 0
    for g in groups:
        placed_tune = n_tune
        placed_held = sum(1 for v in split.values() if v == "held_out")
        # put the group where the shortfall against the 60/40 target is bigger
        short_tune = TARGET_TUNE - placed_tune
        short_held = (len(chosen) - TARGET_TUNE) - placed_held
        side = "tune" if short_tune >= short_held else "held_out"
        for i in g:
            split[i] = side
        if side == "tune":
            n_tune += len(g)
    return split, groups


def main():
    rng = random.Random(SEED)
    chunks = build_corpus()
    equivalents, cluster = equivalence(chunks)
    with open(OUT_DIR / "chunk_clusters.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["chunk_id", "cluster_id", "cluster_size", "equivalent_chunk_ids"])
        sizes = Counter(cluster.values())
        for i in chunks:
            w.writerow([i, cluster[i], sizes[cluster[i]], ";".join(equivalents[i])])

    best, n_valid, n_tried = None, 0, 0
    for _ in range(N_ATTEMPTS):
        n_tried += 1
        chosen = attempt(rng, chunks, cluster)
        if chosen is None or not valid(chosen, chunks):
            continue
        n_valid += 1
        score = page_spread(chosen, chunks)
        if best is None or score > best[0]:
            best = (score, chosen)
        if n_valid >= N_VALID_WANTED:
            break
    if best is None:
        sys.exit("no valid sample found: relax a constraint")
    score, chosen = best
    split, groups = assign_split(rng, chosen, chunks, cluster)

    rows = []
    for i in sorted(chosen, key=lambda i: (POLICIES.index(chunks[i]["policy_id"]), chunks[i]["page_start"], i)):
        c = chunks[i]
        flagged = c["content_flags"]
        rows.append({
            "chunk_id": i, "policy": c["policy_id"], "section_path": " > ".join(c["section_path"]),
            "text_quality": c["text_quality"], "lint_flags": ";".join(c["flags"]),
            "stratum": f"{c['sec_type']}|{'flagged' if flagged else 'unflagged'}"
                       + ("|numbers" if c["has_numbers"] else "") + ("|piece" if "~" in i else ""),
            "split": split[i], "equivalent_chunk_ids": ";".join(equivalents[i]), "n_words": c["n_words"],
            "page_start": c["page_start"], "piece": c["piece"], "est_tokens": c["est_tokens"],
            "cluster_id": cluster[i],
        })
    with open(OUT_DIR / "sample_chunks.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    cs = [chunks[i] for i in chosen]
    print(f"attempts {n_tried}, valid {n_valid}; chosen sample covers {score} distinct (policy, page) pairs")
    print("per policy      :", dict(Counter(c["policy_id"] for c in cs)))
    print("section types   :", dict(Counter(c["sec_type"] for c in cs)))
    print("flagged/unflagged:", sum(bool(c["content_flags"]) for c in cs), "/", sum(not c["content_flags"] for c in cs))
    print("with numbers    :", sum(c["has_numbers"] for c in cs), "| ocr or suspect:",
          sum(c["text_quality"] in ("ocr", "suspect") for c in cs), "| split pieces:", sum("~" in c["chunk_id"] for c in cs),
          "| unflagged and >256 tokens:", sum(not c["content_flags"] and c["est_tokens"] > 256 for c in cs))
    print("split           :", dict(Counter(split.values())), "| groups:", len(groups),
          "sizes", sorted((len(g) for g in groups), reverse=True))
    print("chunks with equivalents elsewhere in the corpus:", sum(bool(equivalents[i]) for i in chosen))


if __name__ == "__main__":
    main()
