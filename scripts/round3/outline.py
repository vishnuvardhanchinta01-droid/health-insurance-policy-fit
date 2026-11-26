"""Round 3: the policy outline = section titles from the section tree (no passage text). Depth = the smallest depth with at least 30 distinct sections.
Each outline line is 'S<k> | <path joined by ' > '>'; section_chunks(policy, k) are the parent chunk ids under that section (used by M4 routing)."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
POLICIES = ("tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire")
MIN_SECTIONS = 30

def _load(pol):
    return [c for c in map(json.loads, open(ROOT / f"data/parsed/chunks/{pol}.jsonl", encoding="utf-8")) if ":wording:" in c["chunk_id"]]

def sections(pol):
    ch = _load(pol)
    for d in (1, 2, 3, 4):
        keys = list(dict.fromkeys(tuple(c["section_path"][:d]) for c in ch))
        if len(keys) >= MIN_SECTIONS: break
    return d, keys, ch

def outline(pol):
    d, keys, _ = sections(pol)
    return [f"S{k} | {' > '.join(key)}" for k, key in enumerate(keys, 1)]

def section_chunks(pol, k):
    d, keys, ch = sections(pol)
    key = keys[k - 1]
    return list(dict.fromkeys((c.get("parent_chunk_id") or c["chunk_id"]) for c in ch if tuple(c["section_path"][:d]) == key))

if __name__ == "__main__":
    for p in POLICIES: print(p, len(outline(p)), outline(p)[:3])
