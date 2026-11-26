#!/usr/bin/env python3
"""Round 2 step 6: merge writer outputs + checker + absence results into eval/questions_v2_final.csv (+ drops file) and eval/round2/final_sanity_15.csv (seed 2026)."""
import csv, json, random, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from r2common import *
import final_io as F, final_build as B

COLS = ["qid", "policy_id", "ocr", "split", "neighbourhood_id", "question", "style", "type", "difficulty", "expected_answer", "support_ids", "needs_multi", "calc", "checker_scores"]
chk = {r["qid"]: r for r in csv.DictReader(open(R2 / "final_checker.csv"))}
rows, drops = [], []
for r in csv.DictReader(open(B.DRAFT)):
    c = chk[r["qid"]]
    why = []
    if c["answerable"] == "no": why.append("answerable=no")
    if c["match"] == "no" or (c["match"] == "partly" and c["answerable"] != "yes"): why.append(f"checker match={c['match']}, answerable={c['answerable']}: {c['note']}")
    if c["numeric_ok"] == "no": why.append("numeric answer does not follow")
    r["checker_scores"] = f"answerable={c['answerable']};match={c['match']};natural={c['natural']};self_contained={c['self_contained']};numeric_ok={c['numeric_ok']}"
    (drops if why else rows).append(dict(r, reason="; ".join(why)) if why else r)
# not-stated: 3 original (verified absent) + 3 replacements
ns = []
for nid, o in B.outs():
    if nid in ("NF-tata-03", "NF-tata-06", "NF-aspire-06") and o.get("not_stated"):
        ns.append((nid, o["not_stated"]["question"], F.nbs()[nid]["policy_id"]))
for p in sorted(B.W.glob("NS2-*.out.json")):
    nid = "NF-" + p.name.split("NF-")[1][:-9]
    ns.append((nid, json.load(open(p))["question"], F.nbs()[nid]["policy_id"]))
for i, (nid, q, pol) in enumerate(ns, 1):
    rows.append(dict(qid=f"final-ns-{i:02d}", policy_id=pol, ocr=pol == "tata_medicare_plus", split="final", neighbourhood_id=nid, question=q, style="plain", type="not_stated",
                     difficulty="not_stated", expected_answer="not stated in the documents", support_ids="", needs_multi=False, calc="", checker_scores="absence: BM25 top-10 + exact-term search + fresh agent: asked fact not stated"))
with open(ROOT / "eval/questions_v2_final.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=COLS); w.writeheader(); w.writerows(rows)
with open(R2 / "final_drops.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=COLS + ["reason"]); w.writeheader(); w.writerows(drops)
ans = [r for r in rows if r["type"] == "answerable"]
print(len(rows), "rows;", len(ans), "answerable;", len(rows) - len(ans), "not stated; drops", [(d["qid"], d["reason"][:60]) for d in drops])
print("difficulty:", dict(Counter(r["difficulty"] for r in ans)), "| direct", sum(r["difficulty"] == "direct" for r in ans), "(cap 15)")
print("per policy:", dict(Counter(r["policy_id"] for r in rows)), "| needs_multi Q2:", sum(r["style"] == "keyword" and str(r["needs_multi"]) == "True" for r in ans), "of", sum(r["style"] == "keyword" for r in ans), "keyword")
# sanity sheet
nbs = F.nbs(); rng = random.Random(2026); pick = rng.sample(ans, 15)
with open(R2 / "final_sanity_15.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["item", "qid", "policy_id", "difficulty", "question", "expected_answer", "supporting chunk text", "your_verdict (ok / bad question / wrong expected answer)", "your_note"])
    for i, r in enumerate(pick, 1):
        txt = {c["id"]: c["text"] for c in nbs[r["neighbourhood_id"]]["chunks"]}
        w.writerow([i, r["qid"], r["policy_id"], r["difficulty"], r["question"], r["expected_answer"], "\n\n".join(f"[{s}] {txt[s]}" for s in r["support_ids"].split(";")), "", ""])
