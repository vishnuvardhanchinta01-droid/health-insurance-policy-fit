"""Phase 2 data: passages (index units) and content-carrying cross-reference edges. Read-only; nothing here writes to data/parsed.

Passage text variants (both use `search_text`, the repaired text):
  plain   search_text
  prefix  "<title>. <search_text>"  (the parent chunk's title; an item passage such as "16. Personal comfort ..." then names its list)
Edges used for expansion: only those that carry content (see CONTENT_TYPES). Plain "Section N" pointers and benefit-precondition
pointers are left out: in the evidence pilot only 36% of graph-added chunks were really needed (docs/design_change_v1.md).
"""
import csv
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
POLICIES = ["tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire"]
CONTENT_TYPES = {"clause", "definition", "section_definition", "excl_code", "annexure"}


def load_passages():
    return [json.loads(line) for line in open(ROOT / "data/parsed/passages.jsonl", encoding="utf-8")]


def passage_text(p, prefix):
    base = p["search_text"]
    title = (p.get("title") or "").strip()
    if prefix and title and not base.lower().startswith(title.lower()):
        return f"{title}. {base}"
    return base


def load_edges():
    """{src parent chunk id: [dst chunk ids]} for resolved content-carrying edges, in file order, no duplicates."""
    out = defaultdict(list)
    for e in csv.DictReader(open(ROOT / "data/parsed/xref_edges.csv", encoding="utf-8")):
        if e["dst_chunk"] and e["ref_type"] in CONTENT_TYPES and e["dst_chunk"] not in out[e["src_chunk"]]:
            out[e["src_chunk"]].append(e["dst_chunk"])
    return dict(out)
