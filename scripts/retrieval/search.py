"""Phase 2 search: BM25, dense, hybrid (RRF), with the variants the experiment compares. No reranker.

Config fields
  retriever  bm25 | dense | hybrid        hybrid = reciprocal rank fusion of the bm25 and dense passage rankings
  prefix     True: passage text starts with the parent chunk's title (and the dense index of that variant is used)
  expand     True: after the ranking is made, each of the top EXPAND_TOP results is followed by the chunks it points to through
             content-carrying cross-reference edges; those chunks take list slots like any other result (no free extra recall)
  parent     True: passage hits are mapped to their parent chunk and de-duplicated (an item hit and its parent are one result)
             False: the top passages are taken as they come and only then mapped to parents, so two items of one list chunk use two slots
Every query is filtered to ONE policy (policy_id): each policy has its own index, nothing from another policy can be returned.
RRF: score(d) = sum over rankings of 1 / (K + rank(d)), K = 60, rank starting at 1 (Cormack et al., 2009).
"""
from dataclasses import dataclass

from bm25 import BM25
from corpus import ROOT, load_edges, load_passages, passage_text

RRF_K, EXPAND_TOP, DEPTH = 60, 3, 50


@dataclass(frozen=True)
class Config:
    retriever: str = "hybrid"
    prefix: bool = False
    expand: bool = False
    parent: bool = True

    @property
    def name(self):
        return f"{self.retriever}|{'prefix' if self.prefix else 'plain'}|{'expand' if self.expand else 'noexp'}|{'parent' if self.parent else 'passage'}"


def rrf(rankings, k=RRF_K):
    """rankings: list of lists of ids, best first -> list of (id, fused score), best first."""
    score = {}
    for r in rankings:
        for pos, i in enumerate(r, 1):
            score[i] = score.get(i, 0.0) + 1.0 / (k + pos)
    return sorted(score.items(), key=lambda x: (-x[1], str(x[0])))


class Searcher:
    def __init__(self, dense=True):
        self.passages = load_passages()
        self.edges = load_edges()
        self.by_policy = {}
        for i, p in enumerate(self.passages):
            self.by_policy.setdefault(p["policy_id"], []).append(i)
        self.bm = {}
        for prefix in (False, True):
            for pol, idx in self.by_policy.items():
                self.bm[(pol, prefix)] = BM25([passage_text(self.passages[i], prefix) for i in idx])
        self.dense_model, self.dense_idx = None, {}
        if dense:
            import numpy as np
            from dense import Dense
            self.dense_model = Dense()
            for name in ("plain", "prefix"):
                z = np.load(ROOT / "data" / "index" / f"dense_{name}.npz")
                self.dense_idx[name == "prefix"] = (z["vecs"], z["win_passage"])

    def _bm25_rank(self, query, pol, prefix):
        idx = self.by_policy[pol]
        sc = self.bm[(pol, prefix)].scores(query)
        order = sorted(range(len(idx)), key=lambda j: (-sc[j], j))[:DEPTH]
        return [(idx[j], sc[j]) for j in order]

    def _dense_rank(self, query, pol, prefix):
        vecs, owner = self.dense_idx[prefix]   # numpy arrays
        q = self.dense_model.encode_query(query)
        sims = vecs @ q
        best = {}
        for w, s in zip(owner, sims):                  # a passage scores as its best window
            if self.passages[w]["policy_id"] == pol and s > best.get(w, -2):
                best[w] = float(s)
        return sorted(best.items(), key=lambda x: (-x[1], x[0]))[:DEPTH]

    def passage_ranking(self, query, pol, cfg):
        """[(passage index, score)] best first; for hybrid the score is the RRF score."""
        if cfg.retriever == "bm25":
            return self._bm25_rank(query, pol, cfg.prefix)
        if cfg.retriever == "dense":
            return self._dense_rank(query, pol, cfg.prefix)
        a, b = self._bm25_rank(query, pol, cfg.prefix), self._dense_rank(query, pol, cfg.prefix)
        return rrf([[i for i, _ in a], [i for i, _ in b]])[:DEPTH]

    def search(self, query, pol, cfg, k=10):
        """Ranked parent chunk ids (length <= k) for the query inside one policy."""
        hits = [self.passages[i]["parent_chunk_id"] for i, _ in self.passage_ranking(query, pol, cfg)]
        if cfg.parent:
            hits = list(dict.fromkeys(hits))
        else:
            hits = hits[:k]                            # passages first, parents second: duplicates stay
        if cfg.expand:
            out = []
            for pos, h in enumerate(hits):
                out.append(h)
                if pos < EXPAND_TOP:
                    out += [d for d in self.edges.get(h, []) if d.split(":")[0] == pol]
            hits = list(dict.fromkeys(out)) if cfg.parent else out
        return hits[:k]
