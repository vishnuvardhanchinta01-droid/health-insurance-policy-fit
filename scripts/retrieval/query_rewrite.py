"""Round 3 query rewriting with a real LLM (through scripts/llm/client.py). Four methods:
  M1 rewrite        one search query in the policy's own vocabulary replaces the question
  M2 multiquery     the question plus 3 rewrites (benefit/limit, exclusion/condition, definition/waiting), fused with RRF (k=60), then the frozen xref expansion
  M3 hyde           a hypothetical clause is the query
  M4 route          the LLM picks up to 3 outline sections; chunks of those sections are moved to the front of the frozen ranking
The LLM sees ONLY the question, the policy name and the policy outline (section titles). It never sees passage text.
The live assistant calls fuse_search(queries, policy) (M2) or run_method(...) when the adoption rule (Step 3) accepted one.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "retrieval")); sys.path.insert(0, str(ROOT / "scripts" / "llm")); sys.path.insert(0, str(ROOT / "scripts" / "round3"))
import client
from outline import outline, section_chunks
from search import Config, rrf, EXPAND_TOP

PROMPTS = ROOT / "scripts/round3/prompts"
FROZEN = Config("hybrid", True, True, True)
NOEXP = Config("hybrid", True, False, True)
SCHEMAS = {
    "m1": {"type": "object", "properties": {"rewrite": {"type": "string"}}, "required": ["rewrite"]},
    "m2": {"type": "object", "properties": {"benefit_or_limit": {"type": "string"}, "exclusion_or_condition": {"type": "string"}, "definition_or_waiting": {"type": "string"}},
           "required": ["benefit_or_limit", "exclusion_or_condition", "definition_or_waiting"]},
    "m3": {"type": "object", "properties": {"hyde": {"type": "string"}}, "required": ["hyde"]},
    "m4": {"type": "object", "properties": {"sections": {"type": "array", "items": {"type": "integer"}}}, "required": ["sections"]},
}
FILES = {"m1": "m1_rewrite.md", "m2": "m2_multiquery.md", "m3": "m3_hyde.md", "m4": "m4_routing.md"}
_searcher = {}


def _s():
    if "s" not in _searcher:
        from search import Searcher
        _searcher["s"] = Searcher(dense=True)
    return _searcher["s"]


def llm_call(method, question, policy):
    """One item per call (the prompts are written for lists; here the list has one item). Returns the parsed JSON object. Cached by the client."""
    common = (PROMPTS / "common.md").read_text()
    task = (PROMPTS / FILES[method]).read_text()
    system = common + "\n" + task.replace("OUTPUT: JSON list:", "OUTPUT (for this single item, a JSON object WITHOUT the id field; the list wrapper is dropped):")
    user = f"POLICY NAME: {policy}\nOUTLINE:\n" + "\n".join(outline(policy)) + f"\n\nQUESTION: {question}"
    return client.generate(system, user, json_schema=SCHEMAS[method], bulk=True)


def expand(hits, policy, edges):
    out = []
    for pos, h in enumerate(hits):
        out.append(h)
        if pos < EXPAND_TOP:
            out += [d for d in edges.get(h, []) if d.split(":")[0] == policy]
    return list(dict.fromkeys(out))


def fuse_search(queries, policy, k=10):
    """M2 retrieval: rank each query with the frozen hybrid retriever (no expansion), RRF k=60 over the rankings, then the frozen xref expansion."""
    s = _s()
    rankings = [s.search(q, policy, NOEXP, k=50) for q in queries]
    fused = [i for i, _ in rrf(rankings)]
    return expand(fused, policy, s.edges)[:k]


def run_method(method, question, policy, k=10, rewrites=None):
    """Ranked parent chunk ids for method in baseline|m1|m2|m3|m4. rewrites: the LLM output when already known."""
    s = _s()
    if method == "baseline":
        return s.search(question, policy, FROZEN, k=k)
    r = rewrites or llm_call(method, question, policy)
    if method == "m1":
        return s.search(r["rewrite"], policy, FROZEN, k=k)
    if method == "m2":
        return fuse_search([question, r["benefit_or_limit"], r["exclusion_or_condition"], r["definition_or_waiting"]], policy, k=k)
    if method == "m3":
        return s.search(r["hyde"], policy, FROZEN, k=k)
    if method == "m4":
        base = s.search(question, policy, FROZEN, k=50)
        n = len(outline(policy))
        routed = set()
        for sec in r["sections"][:3]:
            if isinstance(sec, int) and 1 <= sec <= n:
                routed.update(section_chunks(policy, sec))
        return ([c for c in base if c in routed] + [c for c in base if c not in routed])[:k]
    raise ValueError(method)


def rewrites_for_assistant(question, policy):
    """The three M2 rewrites as a list, for the live assistant (the question itself is added by the caller)."""
    r = llm_call("m2", question, policy)
    return [r["benefit_or_limit"], r["exclusion_or_condition"], r["definition_or_waiting"]]
