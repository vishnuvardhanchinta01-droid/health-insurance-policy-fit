#!/usr/bin/env python3
"""Whole-corpus chunk lint: deterministic, no LLM, covers every wording chunk of the four build policies.

Why: a hand-checked sample of 30 chunks cannot find a defect that hits 3% of 665 chunks (about 60% chance).
A script can look at all of them. The flags are cheap heuristics; the pilot then measures how well they predict
real defects (docs/pilot_chunk_findings.md).

Flags (all documented here so the owner can defend them):
  starts_mid_sentence   first character is a lowercase letter (and not a list marker)
  starts_list_marker    text begins with a list marker such as "(a)", "iv.", "-" (parent context may be missing)
  ends_mid_sentence     last character is a comma or hyphen, or the last word is a connector (and, or, of, the ...);
                        not for a non-final split piece (~1 of 3) and not for a text ending in a web address
  too_short             fewer than 15 words
  too_long              more than 300 words
  tail_of_item          an exclusion code ("Excl14") in the last two lines and the title is not in the text
  garble                text_quality is 'suspect' or garble_score >= 0.15
  ocr_dropout           3 or more rare non-words (not in /usr/share/dict/words, under 3 chunks of the corpus), e.g.
                        "appicable", "load ng"; Annexure sections are skipped (names of places are non-words)
  near_dup              word-trigram Jaccard >= 0.8 with another chunk of the SAME policy
  tokens_gt_256 / tokens_gt_512   estimated tokens = words * 1.35 (no tokenizer is installed and none was installed)

CIS chunks are not linted: they are summary-grade and never ground truth.

Run:  .venv/bin/python scripts/eval/chunk_lint.py
Writes data/eval/chunk_lint.csv and data/eval/chunk_lint_summary.txt
"""
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CHUNKS = ROOT / "data" / "parsed" / "chunks"
OUT_DIR = ROOT / "data" / "eval"
POLICIES = ["tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire"]

TOKENS_PER_WORD = 1.35
JACCARD_NEAR_DUP = 0.8
GARBLE_LIMIT = 0.15
CONNECTORS = {"and", "or", "of", "the", "to", "in", "for", "with", "by", "a", "an", "as", "that", "which",
              "is", "are", "if", "on", "at", "from", "than", "any", "such"}
LIST_MARKER = re.compile(r"^\s*(\(?[a-zA-Z0-9]{1,4}[\).]|[-•*–])\s+\S")
EXCL_CODE = re.compile(r"Excl\d+")
FLAGS = ["starts_mid_sentence", "starts_list_marker", "ends_mid_sentence", "too_short", "too_long",
         "tail_of_item", "garble", "ocr_dropout", "near_dup", "tokens_gt_256", "tokens_gt_512"]


def words(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def trigrams(text):
    w = words(text)
    if len(w) < 3:
        return {tuple(w)} if w else set()
    return {tuple(w[i:i + 3]) for i in range(len(w) - 2)}


def jaccard(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def load(policy):
    with open(CHUNKS / f"{policy}.jsonl") as f:
        return [json.loads(line) for line in f]


def load_dictionary(path="/usr/share/dict/words"):
    with open(path, errors="ignore") as f:
        return {w.strip().lower() for w in f}


def rare_nonwords(text, dictionary, corpus_freq):
    out = []
    for w in re.findall(r"[a-z]{4,}", text.lower()):
        known = any(w[:len(w) - k] in dictionary for k in (0, 1, 2, 3) if len(w) - k >= 4)
        if not known and corpus_freq[w] < 3:
            out.append(w)
    return out


def lint_chunk(c, dictionary, corpus_freq):
    text = c["text"].strip()
    lines = [ln for ln in text.split("\n") if ln.strip()]
    n_words = len(text.split())
    flags = []
    if LIST_MARKER.match(text):
        flags.append("starts_list_marker")
    elif text and text[0].islower():
        flags.append("starts_mid_sentence")  # a lowercase list marker such as "i." is not a mid-sentence start
    last_word = re.findall(r"[A-Za-z]+", text[-30:])
    last_token = text.split()[-1] if text.split() else ""
    ends_in_url = bool(re.search(r"[a-z]\.[a-z]{2,}$", last_token))  # "www.bimabharosa.irdai.gov.in": that "in" is a domain
    i_piece, n_piece = (int(x) for x in c["piece"].split("/"))
    not_last_piece = i_piece < n_piece  # a size split ends where the size limit falls, the next piece continues
    if (text and not ends_in_url and not not_last_piece
            and (text[-1] in ",-" or (last_word and last_word[-1].lower() in CONNECTORS and text[-1].isalpha()))):
        flags.append("ends_mid_sentence")
    if n_words < 15:
        flags.append("too_short")
    if n_words > 300:
        flags.append("too_long")
    tail = "\n".join(lines[-2:])
    if EXCL_CODE.search(tail) and c["title"].lower()[:40] not in text.lower():
        flags.append("tail_of_item")
    if c["text_quality"] == "suspect" or c["garble_score"] >= GARBLE_LIMIT:
        flags.append("garble")
    if not c["section_path"][0].startswith("Annexure") and len(rare_nonwords(text, dictionary, corpus_freq)) >= 3:
        flags.append("ocr_dropout")
    est = n_words * TOKENS_PER_WORD
    if est > 256:
        flags.append("tokens_gt_256")
    if est > 512:
        flags.append("tokens_gt_512")
    return flags, n_words, est


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rows = []
    dictionary = load_dictionary()
    all_chunks = {p: load(p) for p in POLICIES}
    corpus_freq = Counter(w for cs in all_chunks.values() for c in cs for w in set(re.findall(r"[a-z]{4,}", c["text"].lower())))
    for policy in POLICIES:
        chunks = all_chunks[policy]
        grams = [trigrams(c["text"]) for c in chunks]
        dups = defaultdict(list)
        nearest = {i: (0.0, "") for i in range(len(chunks))}  # info only: closest neighbour, whatever the score
        for i in range(len(chunks)):
            for j in range(i + 1, len(chunks)):
                sim = jaccard(grams[i], grams[j])
                if sim >= JACCARD_NEAR_DUP:
                    dups[i].append(chunks[j]["chunk_id"])
                    dups[j].append(chunks[i]["chunk_id"])
                if sim > nearest[i][0]:
                    nearest[i] = (sim, chunks[j]["chunk_id"])
                if sim > nearest[j][0]:
                    nearest[j] = (sim, chunks[i]["chunk_id"])
        for i, c in enumerate(chunks):
            flags, n_words, est = lint_chunk(c, dictionary, corpus_freq)
            if dups[i]:
                flags.append("near_dup")
            rows.append({
                "chunk_id": c["chunk_id"], "policy": policy, "section_top": c["section_path"][0],
                "chunk_type": c["chunk_type"], "piece": c["piece"], "page_start": c["page_start"],
                "text_quality": c["text_quality"], "n_words": n_words, "est_tokens": round(est),
                "garble_score": c["garble_score"], "flags": ";".join(flags),
                "near_dup_ids": ";".join(dups[i]),
                "nearest_jaccard": round(nearest[i][0], 2), "nearest_id": nearest[i][1],
            })
    with open(OUT_DIR / "chunk_lint.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    by_flag = {fl: Counter() for fl in FLAGS}
    flagged = Counter()
    total = Counter(r["policy"] for r in rows)
    for r in rows:
        fl = [x for x in r["flags"].split(";") if x]
        if [x for x in fl if not x.startswith("tokens_")]:
            flagged[r["policy"]] += 1
        for x in fl:
            by_flag[x][r["policy"]] += 1
    lines = [f"{'flag':<22}" + "".join(f"{p[:14]:>16}" for p in POLICIES) + f"{'all':>8}"]
    for fl in FLAGS:
        lines.append(f"{fl:<22}" + "".join(f"{by_flag[fl][p]:>16}" for p in POLICIES) + f"{sum(by_flag[fl].values()):>8}")
    lines.append(f"{'any flag (not tokens)':<22}" + "".join(f"{flagged[p]:>16}" for p in POLICIES) + f"{sum(flagged.values()):>8}")
    lines.append(f"{'chunks':<22}" + "".join(f"{total[p]:>16}" for p in POLICIES) + f"{sum(total.values()):>8}")
    summary = "\n".join(lines)
    (OUT_DIR / "chunk_lint_summary.txt").write_text(summary + "\n")
    print(summary)


if __name__ == "__main__":
    main()
