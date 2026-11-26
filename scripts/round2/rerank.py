"""Round 2 step 4: optional cross-encoder rerank in front of the frozen hybrid|prefix retrieval.
Top RERANK_IN parents of the hybrid list (before expansion), scored as (question, passage text as embedded: parent-title prefix) by
cross-encoder/ms-marco-MiniLM-L-6-v2 on CPU, best RERANK_KEEP kept, then the same xref expansion as the frozen config (top-3 results take their content edges)."""
import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "retrieval"))
from search import Config, EXPAND_TOP, Searcher
from corpus import passage_text

RERANK_IN, RERANK_KEEP = 20, 10
HYBRID = Config("hybrid", True, False, True)
MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"


class Reranker:
    def __init__(self, searcher):
        from sentence_transformers import CrossEncoder
        self.s, self.ce = searcher, CrossEncoder(MODEL, device="cpu", max_length=512)

    def search(self, query, pol, rerank=True, expand=True, k=10):
        s = self.s
        best = {}                                   # parent id -> best-ranked passage index
        for i, _ in s.passage_ranking(query, pol, HYBRID):
            best.setdefault(s.passages[i]["parent_chunk_id"], i)
        parents = list(best)[:RERANK_IN if rerank else RERANK_KEEP * 5]
        if rerank:
            scores = self.ce.predict([(query, passage_text(s.passages[best[p]], True)) for p in parents], show_progress_bar=False)
            parents = [p for p, _ in sorted(zip(parents, scores), key=lambda x: -x[1])][:RERANK_KEEP]
        hits = parents
        if expand:
            out = []
            for pos, h in enumerate(hits):
                out.append(h)
                if pos < EXPAND_TOP:
                    out += [d for d in s.edges.get(h, []) if d.split(":")[0] == pol]
            hits = list(dict.fromkeys(out))
        return hits[:k]
