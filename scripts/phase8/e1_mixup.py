"""E1: cross-policy mix-up. The frozen retrieval (hybrid|prefix|expand|parent, top 5) run WITHOUT the policy filter.
BM25 and dense are scored over the passages of all four policies together (BM25 idf is therefore global, not per policy), fused by RRF,
mapped to parent chunks, then the frozen xref expansion is applied. Wrong policy = the chunk id's policy prefix differs from the question's policy."""
import csv, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "retrieval"))
import numpy as np
from bm25 import BM25
from corpus import load_passages, load_edges, passage_text
from dense import Dense
from search import rrf, DEPTH, EXPAND_TOP

P = load_passages(); EDGES = load_edges()
bm = BM25([passage_text(p, True) for p in P])
D = Dense(); z = np.load(ROOT / "data/index/dense_prefix.npz"); vecs, owner = z["vecs"], z["win_passage"]


def search_all(q, k=5):
    sc = bm.scores(q)
    a = sorted(range(len(P)), key=lambda j: (-sc[j], j))[:DEPTH]
    sims = vecs @ D.encode_query(q); best = {}
    for w, s in zip(owner, sims):
        if s > best.get(w, -2): best[w] = float(s)
    b = [i for i, _ in sorted(best.items(), key=lambda x: (-x[1], x[0]))[:DEPTH]]
    fused = [i for i, _ in rrf([a, b])[:DEPTH]]
    hits = list(dict.fromkeys(P[i]["parent_chunk_id"] for i in fused))
    out = []
    for pos, h in enumerate(hits):
        out.append(h)
        if pos < EXPAND_TOP:
            out += [d for d in EDGES.get(h, []) if d.split(":")[0] == h.split(":")[0]]
    return list(dict.fromkeys(out))[:k]


rows = []
for f, split in (("eval/questions_v2.csv", "tune"), ("eval/questions_v2_final.csv", "final")):
    for q in csv.DictReader(open(ROOT / f, encoding="utf-8")):
        if q["split"] != split: continue
        hits = search_all(q["question"])
        pols = [h.split(":")[0] for h in hits]
        wrong = [p != q["policy_id"] for p in pols]
        rows.append(dict(split=split, qid=q["qid"], policy_id=q["policy_id"], n_hits=len(hits), n_wrong=sum(wrong), top1_wrong=int(bool(wrong) and wrong[0]),
                         wrong_policies=";".join(sorted({p for p in pols if p != q["policy_id"]})), hits=";".join(hits)))
with open(ROOT / "eval/phase8/mixup.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


def summ(rs):
    n = sum(r["n_hits"] for r in rs)
    return len(rs), n, sum(r["n_wrong"] for r in rs), sum(r["top1_wrong"] for r in rs)


print("slice,questions,passages,wrong_passages,share_wrong_top5,top1_wrong,share_top1_wrong")
lines = []
def show(name, rs):
    nq, n, w, t = summ(rs); lines.append(f"{name},{nq},{n},{w},{w/n:.3f},{t},{t/nq:.3f}")
show("all", rows)
for s in ("tune", "final"): show(s, [r for r in rows if r["split"] == s])
for p in ("tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire"): show(p, [r for r in rows if r["policy_id"] == p])
# ReAssure <-> Aspire (both Niva Bupa): wrong passages that came from the sibling policy
for a, b in (("niva_reassure", "niva_aspire"), ("niva_aspire", "niva_reassure")):
    rs = [r for r in rows if r["policy_id"] == a]
    sib = sum(r["hits"].count(b + ":") for r in rs); tot = sum(r["n_hits"] for r in rs)
    top = sum(1 for r in rs if r["hits"].startswith(b + ":"))
    lines.append(f"pair {a}->{b},{len(rs)},{tot},{sib},{sib/tot:.3f},{top},{top/len(rs):.3f}")
print("\n".join(lines))
open(ROOT / "eval/phase8/mixup_summary.csv", "w").write("slice,questions,passages,wrong_passages,share_wrong_top5,top1_wrong,share_top1_wrong\n" + "\n".join(lines) + "\n")
