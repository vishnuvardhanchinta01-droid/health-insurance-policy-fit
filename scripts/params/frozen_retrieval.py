"""Thin wrapper around the FROZEN retrieval config v2 (hybrid|prefix|expand|parent). It only calls the frozen searcher; it changes nothing.
Returns chunk dicts (from data/parsed/chunks/<policy>.jsonl) for a query, parents expanded to all their pieces."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts/retrieval")); sys.path.insert(0, str(ROOT / "scripts/eval"))
from search import Searcher
from score_phase2 import ALL_CONFIGS

POLICIES = ("tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire")
FROZEN = "hybrid|prefix|expand|parent"
_state = {}


def _load():
    if not _state:
        cfg = next(c for c in ALL_CONFIGS if c.name == FROZEN)
        ch = {}
        for p in POLICIES:
            for line in open(ROOT / "data/parsed/chunks" / f"{p}.jsonl", encoding="utf-8"):
                c = json.loads(line); ch[c["chunk_id"]] = c
        by_parent = {}
        for c in ch.values():
            by_parent.setdefault(c["parent_chunk_id"], []).append(c["chunk_id"])
        _state.update(cfg=cfg, ch=ch, by_parent=by_parent, s=Searcher(dense=True))
    return _state


def chunk_table():
    return _load()["ch"]


def search(query, policy, k=5):
    """chunk dicts, best first (parents mapped to their pieces)."""
    st = _load()
    out = []
    for pid in st["s"].search(query, policy, st["cfg"], k=k):
        for cid in st["by_parent"].get(pid, [pid] if pid in st["ch"] else []):
            if cid not in [c["chunk_id"] for c in out]:
                out.append(st["ch"][cid])
    return out
