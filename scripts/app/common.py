"""Shared helpers for the live assistant: retrieval (frozen config v2), chunk text, review queue."""
import re
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
for sub in ("retrieval", "llm", "verify", "cost", "round2"):
    sys.path.insert(0, str(ROOT / "scripts" / sub))

POLICIES = ("tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire")
NAMES = dict(tata_medicare_plus="Tata Medicare Plus", care_classic="Care Classic", niva_reassure="Niva Bupa ReAssure", niva_aspire="Niva Bupa Aspire")
QUEUE = ROOT / "eval/phase7/review_queue.jsonl"
FROZEN_CFG = "hybrid|prefix|expand|parent"        # eval/round2/FROZEN_v2.json: reranker not adopted
DISCLAIMER = "Decision support on public policy documents. It is not insurance advice."
_state = {}


def chunks():
    if "chunks" not in _state:
        ch = {}
        for p in POLICIES:
            for line in open(ROOT / "data/parsed/chunks" / f"{p}.jsonl", encoding="utf-8"):
                c = json.loads(line)
                ch[c["chunk_id"]] = c
        _state["chunks"] = ch
    return _state["chunks"]


def searcher():
    if "s" not in _state:
        from search import Config, Searcher
        _state["s"] = Searcher(dense=True)
        r, p, e, par = FROZEN_CFG.split("|")
        _state["cfg"] = Config(r, p == "prefix", e == "expand", par == "parent")
    return _state["s"], _state["cfg"]


def retrieve(query, policy, k=5):
    s, cfg = searcher()
    return s.search(query, policy, cfg, k=k)


def passage_dict(ids):
    ch = chunks()
    return {i: ch[i]["text"].strip() for i in ids if i in ch}


def page_of(cid):
    c = chunks().get(cid)
    return (c["page_start"] if c["page_start"] == c["page_end"] else f"{c['page_start']}-{c['page_end']}") if c else "?"


def queue_add(reason, **fields):
    """Append one row to the review queue (flagged answers, not-stated cases, Verifier refusals, missing fields)."""
    QUEUE.parent.mkdir(parents=True, exist_ok=True)
    row = dict(time=time.strftime("%Y-%m-%dT%H:%M:%S"), reason=reason, **fields)
    with open(QUEUE, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


PAGE_MISSING = re.compile(r"\(page\s+(?!\d)[^)]*\)", re.I)


def page_n_a(text):
    """The model words a missing page in several ways, e.g. '(page not shown in the passages)'; show one fixed phrase. '(page 12)' is kept."""
    return PAGE_MISSING.sub("page n/a", text)
