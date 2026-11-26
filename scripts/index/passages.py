#!/usr/bin/env python3
"""B2: item-level passages (index-time structure; chunk ids stay unchanged).

A long list chunk such as Care's "Specific Exclusions" (items 15 to 18: document charges, TV and toiletries, RMO
charges, nuclear attack) is ONE chunk, so a question about the TV charge competes with the nuclear-weapons wording
in the same embedding. Here such a chunk is cut into one passage per item. Every passage keeps `parent_chunk_id`
(the answer is still generated from the parent, and recall is scored on the parent) and carries the parent's title
as a prefix so an item is not an orphan ("Specific Exclusions: 16. Personal comfort ...").

A chunk is split only when ALL of these hold:
  - it has a run of 4 or more consecutive top-level markers (1. 2. 3. 4. / a. b. c. d. / (i) (ii) (iii) (iv)); when
    several runs exist the OUTERMOST one (the one that starts first) wins, markers of another style inside an item
    are nested text of that item;
  - the items are independent: the list is not conjunctive (no non-last item ends in "and" / "or", and the lead-in
    does not say "all the following/below conditions" or "all minimum criteria"), because splitting "a. ... b. ... and; c." would drop the
    "all of these must hold" meaning;
  - the items average 8 words or more (shorter ones are name lists, a passage of 4 words is not a useful unit).
Every other chunk passes through as exactly one passage. Text before the first marker becomes an `intro` passage.

text_quality: chunks declared as truncated at the source (KNOWN_SOURCE_TRUNCATION in tests/phase1/test_excl_items.py)
get "truncated_source" and must never be used as evidence; every other chunk keeps its own text_quality.

Run:  .venv/bin/python scripts/index/passages.py       -> data/parsed/passages.jsonl and a count report
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tests" / "phase1"))
sys.path.insert(0, str(ROOT / "scripts" / "eval"))
from test_excl_items import KNOWN_SOURCE_TRUNCATION  # noqa: E402

CHUNKS = ROOT / "data" / "parsed" / "chunks"
OUT = ROOT / "data" / "parsed" / "passages.jsonl"
POLICIES = ["tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire"]
MIN_ITEMS, MIN_AVG_WORDS = 4, 8

ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6, "vii": 7, "viii": 8, "ix": 9, "x": 10, "xi": 11, "xii": 12}
NUM_RE = re.compile(r"^\(?(\d{1,3})[.)]\s+\S")
ALPHA_RE = re.compile(r"^\(?([a-z])[.)]\s+\S")
ROMAN_RE = re.compile(r"^\(?(xii|xi|x|ix|viii|vii|vi|v|iv|iii|ii|i)[.)]\s+\S")
LEAD_ALL = re.compile(r"\b(?:all|each|every)\s+(?:of\s+)?the\s+(?:below|following|above)\b"
                      r"|\ball\b[^.:\n]{0,40}\b(?:criteria|conditions|requirements)\b", re.I)  # "complies with all minimum criteria as under:"
CONNECTED = re.compile(r"\b(?:and|or)\s*[;,]?\s*$", re.I)


def markers(lines):
    """[(line_index, style, value)] for every line that starts with a list marker."""
    out = []
    for i, line in enumerate(lines):
        s = line.strip()
        m = NUM_RE.match(s)
        if m:
            out.append((i, "n", int(m.group(1))))
        m = ROMAN_RE.match(s)
        if m:
            out.append((i, "r", ROMAN[m.group(1)]))
        m = ALPHA_RE.match(s)
        if m:
            out.append((i, "a", ord(m.group(1)) - 96))
    return out


def runs(marks):
    """Maximal runs of consecutive values inside one style (1,2,3,4 / a,b,c,d), nested styles in between are ignored."""
    result = []
    for style in ("n", "a", "r"):
        cur = []
        for i, st, v in marks:
            if st != style:
                continue
            if cur and v == cur[-1][1] + 1:
                cur.append((i, v))
            else:
                if len(cur) >= MIN_ITEMS:
                    result.append((style, cur))
                cur = [(i, v)]
        if len(cur) >= MIN_ITEMS:
            result.append((style, cur))
    return result


def find_items(text):
    """Returns (intro_lines, [item_lines...]) or None when the chunk is not a list of independent items."""
    lines = text.split("\n")
    candidates = runs(markers(lines))
    if not candidates:
        return None
    style, run = min(candidates, key=lambda c: (c[1][0][0], -len(c[1])))  # outermost = starts first, then longest
    starts = [i for i, _ in run]
    bounds = starts + [len(lines)]
    items = [lines[bounds[k]:bounds[k + 1]] for k in range(len(starts))]
    intro = lines[:starts[0]]
    if LEAD_ALL.search(" ".join(intro)):
        return None
    if any(CONNECTED.search(" ".join(it).strip()) for it in items[:-1]):
        return None
    if sum(len(" ".join(it).split()) for it in items) / len(items) < MIN_AVG_WORDS:
        return None
    return intro, items


def split_search_text(search_text, items):
    """Cut the parent's repaired search_text at the items' first words; None if an anchor is not found in order."""
    positions, pos = [], 0
    low = search_text.lower()
    for it in items:
        head = re.sub(r"\s+", " ", " ".join(it[0].split()[:4])).lower()
        j = low.find(head, pos)
        if j < 0:
            return None
        positions.append(j)
        pos = j + 1
    positions.append(len(search_text))
    return [search_text[positions[k]:positions[k + 1]].strip() for k in range(len(items))]


def passage(chunk, pid, kind, item_text, marker, search_text, quality):
    title = chunk["title"].strip().rstrip(":")
    return {
        "passage_id": pid, "parent_chunk_id": chunk["chunk_id"], "policy_id": chunk["policy_id"], "passage_kind": kind,
        "item_marker": marker, "title": title, "section_path": chunk["section_path"],
        "text": f"{title}: {item_text}" if kind != "whole" else chunk["text"],
        "item_text": item_text, "search_text": search_text, "text_quality": quality,
        "page_start": chunk["page_start"], "page_end": chunk["page_end"], "chunk_type": chunk["chunk_type"],
        "n_words": len(item_text.split()),
    }


def build():
    out = []
    for policy in POLICIES:
        for line in open(CHUNKS / f"{policy}.jsonl"):
            c = json.loads(line)
            quality = "truncated_source" if c["chunk_id"] in KNOWN_SOURCE_TRUNCATION else c["text_quality"]
            found = find_items(c["text"])
            if not found:
                out.append(passage(c, c["chunk_id"], "whole", c["text"], "", c["search_text"], quality))
                continue
            intro, items = found
            sts = split_search_text(c["search_text"], items)
            if any(l.strip() for l in intro):
                out.append(passage(c, f"{c['chunk_id']}#0", "intro", "\n".join(intro).strip(),
                                   "", " ".join("\n".join(intro).split()), quality))
            for k, it in enumerate(items, 1):
                item_text = "\n".join(it).strip()
                marker = it[0].strip().split()[0]
                st = sts[k - 1] if sts else " ".join(item_text.split())
                p = passage(c, f"{c['chunk_id']}#{k}", "item", item_text, marker, st, quality)
                p["search_text_source"] = "parent_aligned" if sts else "item_text"
                out.append(p)
    return out


def main():
    out = build()
    with open(OUT, "w", encoding="utf-8") as f:
        for p in out:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    kinds = Counter(p["passage_kind"] for p in out)
    split_parents = {p["parent_chunk_id"] for p in out if p["passage_kind"] == "item"}
    n_chunks = sum(1 for pol in POLICIES for _ in open(CHUNKS / f"{pol}.jsonl"))
    print(f"chunks {n_chunks} -> passages {len(out)}: whole {kinds['whole']}, item {kinds['item']}, intro {kinds['intro']}; "
          f"{len(split_parents)} chunks split")
    by_pol = Counter(p["policy_id"] for p in out if p["passage_kind"] == "item")
    print("item passages per policy:", dict(by_pol))
    print("search_text aligned to parent for", sum(p.get("search_text_source") == "parent_aligned" for p in out if p["passage_kind"] == "item"),
          "of", kinds["item"], "item passages")
    print("truncated_source:", [p["passage_id"] for p in out if p["text_quality"] == "truncated_source"])


if __name__ == "__main__":
    main()
