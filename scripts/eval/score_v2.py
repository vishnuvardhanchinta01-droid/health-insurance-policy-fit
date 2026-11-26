#!/usr/bin/env python3
"""v2 Step 4: retrieval scoring on eval/questions_v2.csv (no LLM). Uses scripts/retrieval (BM25, dense, hybrid; 24 configs).

Per answerable question (parent-chunk level; ranked list of parent chunk ids from Searcher.search):
  section-hit@k      at least one retrieved chunk belongs to the question's neighbourhood
  anchor-hit@5       the neighbourhood's anchor chunk is in the top 5
  support-found@k    share of the writer's support_ids retrieved (WRITER-DECLARED, NOT OWNER-VERIFIED), k = 5 and 10
  coverage@10        share of the neighbourhood's chunks in the top 10
Floors: random top-k from the same policy's chunks (mean of 200 draws per question, seed 42) and BM25 plain (config bm25|plain|noexp|parent).
Not-stated questions: top-1 score only (raw BM25, raw dense cosine, and the hybrid RRF score).
Protocol: --split tune (all configs) -> pick ONE -> write "PHASE2 FROZEN CONFIG: <name> | sha256 ..." to log.md -> --split held_out ONCE with that config.
Also --gold-checked scores eval/gold_checked_v1.csv at chunk level (recall@5/@10, all-found, MRR of the first gold chunk) with the same configs.
Run: .venv/bin/python scripts/eval/score_v2.py --split tune
"""
import argparse
import csv
import hashlib
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "retrieval"))
sys.path.insert(0, str(ROOT / "scripts" / "eval"))
from score_phase2 import ALL_CONFIGS, Config, Searcher, metrics, top1_score  # noqa: E402

OUT_CSV, OUT_MD, RUNS = ROOT / "eval/retrieval_v2_results.csv", ROOT / "eval/retrieval_v2_results.md", ROOT / "eval/retrieval_v2_runs.json"
FIELDS = ["split", "config", "group_type", "group", "n", "section_hit5", "section_hit10", "anchor_hit5", "support_found5", "support_found10", "coverage10"]
MET = ["section_hit5", "section_hit10", "anchor_hit5", "support_found5", "support_found10", "coverage10"]
FLOOR_DRAWS = 200


def full(pol, i):
    return i if ":" in i else f"{pol}:wording:{i}"


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def load():
    nbs = {}
    for l in open(ROOT / "eval/neighbourhoods_v2.jsonl", encoding="utf-8"):
        n = json.loads(l)
        nbs[n["neighbourhood_id"]] = n
    qs = list(csv.DictReader(open(ROOT / "eval/questions_v2.csv")))
    return nbs, qs


def question_metrics(ranked, nb, q):
    pol = q["policy_id"]
    nbids = {full(pol, c) for c in nb["chunk_ids"]}
    sup = [full(pol, s) for s in q["support_ids"].split(";") if s]
    anchor = full(pol, nb["anchor"])
    r5, r10 = ranked[:5], ranked[:10]
    return dict(section_hit5=float(bool(set(r5) & nbids)), section_hit10=float(bool(set(r10) & nbids)), anchor_hit5=float(anchor in r5),
                support_found5=len(set(r5) & set(sup)) / len(sup), support_found10=len(set(r10) & set(sup)) / len(sup),
                coverage10=len(set(r10) & nbids) / len(nbids))


def random_floor(pool, nb, q, rng):
    acc = defaultdict(float)
    pol = q["policy_id"]
    for _ in range(FLOOR_DRAWS):
        ranked = rng.sample(pool[pol], 10)
        for k, v in question_metrics(ranked, nb, q).items():
            acc[k] += v / FLOOR_DRAWS
    return dict(acc)


def groups_of(q, nb):
    return [("all", "all"), ("policy", q["policy_id"]), ("style", q["style"]), ("needs_multi", "multi" if q["needs_multi"] == "True" else "single"),
            ("ocr", "tata_ocr" if q["ocr"] == "True" else "non_ocr")]


def aggregate(items, split, name):
    g = defaultdict(list)
    for q, m in items:
        for key in groups_of(q, None):
            g[key].append(m)
    return [dict(split=split, config=name, group_type=gt, group=gv, n=len(ms), **{k: round(sum(m[k] for m in ms) / len(ms), 3) for k in MET}) for (gt, gv), ms in sorted(g.items())]


def frozen_config():
    for line in (ROOT / "log.md").read_text().splitlines():
        if "PHASE2 FROZEN CONFIG:" in line:
            name = line.split("FROZEN CONFIG:")[1].split(" | sha256")[0].strip()
    try:
        return name
    except NameError:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["tune", "held_out"], required=True)
    ap.add_argument("--configs", default="all")
    ap.add_argument("--gold-checked", action="store_true")
    a = ap.parse_args()
    cfgs = ALL_CONFIGS if a.configs == "all" else [c for c in ALL_CONFIGS if c.name in a.configs.split(",")]
    runs = json.load(open(RUNS)) if RUNS.exists() else {}
    if a.split == "held_out":
        fz = frozen_config()
        if not fz:
            sys.exit("refused: no 'PHASE2 FROZEN CONFIG:' line in log.md")
        FLOOR_CFG = "bm25|plain|noexp|parent"          # the fixed baseline may also be run on held_out: it is a floor, not a tuned choice
        if [c.name for c in cfgs] not in ([fz], [FLOOR_CFG]):
            sys.exit(f"refused: held_out runs only with the frozen config {fz!r} (or the {FLOOR_CFG} floor)")
        if "held_out" in runs and not a.gold_checked and [c.name for c in cfgs] == [fz]:
            sys.exit(f"refused: held_out was already run ({runs['held_out']}); it is used once.")
        if sha(ROOT / "eval/questions_v2.csv") not in (ROOT / "log.md").read_text():
            sys.exit("refused: eval/questions_v2.csv changed since it was frozen in log.md")
    nbs, qs = load()
    searcher = Searcher(dense=any(c.retriever != "bm25" for c in cfgs))
    pool = defaultdict(list)
    for p in searcher.passages:
        if p["parent_chunk_id"] not in pool[p["policy_id"]]:
            pool[p["policy_id"]].append(p["parent_chunk_id"])
    if a.gold_checked:
        return gold_checked(searcher, cfgs, a.split, runs)
    ans = [q for q in qs if q["split"] == a.split and q["type"] == "answerable"]
    ns = [q for q in qs if q["split"] == a.split and q["type"] == "not_stated"]
    print(f"{a.split}: {len(ans)} answerable, {len(ns)} not-stated, {len(cfgs)} configs")
    rows, per_q = [], {}
    rng = random.Random(42)
    floor = [(q, random_floor(pool, nbs[q["neighbourhood_id"]], q, rng)) for q in ans]
    rows += aggregate(floor, a.split, "FLOOR random top-k same policy (mean of 200 draws)")
    for cfg in cfgs:
        items = []
        for q in ans:
            ranked = searcher.search(q["question"], q["policy_id"], cfg, k=10)
            items.append((q, dict(question_metrics(ranked, nbs[q["neighbourhood_id"]], q), ranked=ranked)))
        per_q[cfg.name] = items
        rows += aggregate([(q, {k: m[k] for k in MET}) for q, m in items], a.split, cfg.name)
        for q in ns:
            rows.append(dict(split=a.split, config=cfg.name, group_type="not_stated_top1", group=q["qid"], n=1, section_hit5=round(top1_score(searcher, q["question"], q["policy_id"], cfg), 4)))
        if cfg.retriever == "hybrid":
            for comp in ("bm25", "dense"):
                c2 = Config(comp, cfg.prefix, False, True)
                for q in ns:
                    rows.append(dict(split=a.split, config=cfg.name, group_type=f"not_stated_top1_{comp}", group=q["qid"], n=1, section_hit5=round(top1_score(searcher, q["question"], q["policy_id"], c2), 4)))
                v = [top1_score(searcher, q["question"], q["policy_id"], c2) for q in ans]
                rows.append(dict(split=a.split, config=cfg.name, group_type=f"answerable_top1_mean_{comp}", group="all", n=len(v), section_hit5=round(sum(v) / len(v), 4)))
    write(rows, per_q, nbs, a.split, cfgs)
    key = a.split if (a.split == "tune" or cfgs[0].name != "bm25|plain|noexp|parent") else "held_out_floor"
    runs[key] = {"configs": [c.name for c in cfgs]} if a.split != "tune" else {"configs": "all"}
    json.dump(runs, open(RUNS, "w"), indent=1)


def gold_checked(searcher, cfgs, split, runs):
    rows = [r for r in csv.DictReader(open(ROOT / "eval/gold_checked_v1.csv")) if r["split"] == split and r["type"] == "answerable"]
    out = []
    for cfg in cfgs:
        ms = []
        for r in rows:
            gold = [g for g in r["evidence_ids"].split(";") if g]
            ranked = searcher.search(r["question"], r["policy_id"], cfg, k=10)
            ms.append(metrics(ranked, gold, gold[0]))
        n = max(1, len(ms))
        out.append(dict(config=cfg.name, n=len(ms), **{k: round(sum(m[k] for m in ms) / n, 3) for k in ("recall5", "recall10", "all5", "all10", "mrr_anchor")}))
    path = ROOT / f"eval/gold_checked_v1_results_{split}.csv"
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    print("gold_checked_v1", split, len(rows), "answerable rows ->", path.name)
    for o in sorted(out, key=lambda o: -o["all10"])[:6]:
        print(" ", o)


def write(rows, per_q, nbs, split, cfgs):
    old = [r for r in csv.DictReader(open(OUT_CSV))] if OUT_CSV.exists() else []
    names = {c.name for c in cfgs} | {r["config"] for r in rows}
    keep = [r for r in old if not (r["split"] == split and r["config"] in names)]
    allrows = keep + [{k: r.get(k, "") for k in FIELDS} for r in rows]
    with open(OUT_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(allrows)
    hdr = "| config | n | section-hit@5 | section-hit@10 | anchor-hit@5 | support-found@5* | support-found@10* | coverage@10 |\n|---|---|---|---|---|---|---|---|"
    line = lambda r: f"| {r['config'] if 'config' in r else r['group']} | {r['n']} | " + " | ".join(str(r[k]) for k in MET) + " |"
    md = ["# Retrieval results v2 (generated by scripts/eval/score_v2.py)", "",
          "Parent-chunk level. section-hit = at least one retrieved chunk is in the question's neighbourhood (easier than chunk-level recall). "
          "*support-found uses the writer's support_ids: writer-declared, NOT owner-verified. coverage@10 = share of the neighbourhood's chunks in the top 10.", ""]
    for sp in ("tune", "held_out"):
        sel = [r for r in allrows if r["split"] == sp and r["group_type"] == "all"]
        if not sel:
            continue
        md += [f"## {sp}: all configs (all questions)", "", hdr]
        for r in sorted(sel, key=lambda r: (not r["config"].startswith("FLOOR"), -float(r["support_found5"]), -float(r["support_found10"]))):
            md.append(line(r))
        real = [r for r in sel if not r["config"].startswith("FLOOR")]
        best = max(real, key=lambda r: (float(r["support_found5"]), float(r["support_found10"])))["config"]
        floor = [r["config"] for r in sel if r["config"].startswith("FLOOR")]
        md += ["", f"Ranking: support-found@5, then @10. Floors: the FLOOR row and `bm25|plain|noexp|parent`."]
        for cname in dict.fromkeys([best, "bm25|plain|noexp|parent"] + floor):
            part = [r for r in allrows if r["split"] == sp and r["config"] == cname and r["group_type"] in ("policy", "style", "needs_multi", "ocr")]
            if part:
                md += ["", f"### {sp}: {cname} by group", "", hdr.replace("| config |", "| group |")] + [line(dict(r, config=f"{r['group_type']}={r['group']}")) for r in part]
        nsr = [r for r in allrows if r["split"] == sp and r["config"] == best and r["group_type"].startswith(("not_stated_top1", "answerable_top1_mean"))]
        if nsr:
            md += ["", f"### {sp}: top-1 scores, {best} (not-stated questions; the mean over answerable ones for comparison)", "", "| item | score |", "|---|---|"]
            md += [f"| {r['group_type']} {r['group']} | {r['section_hit5']} |" for r in nsr]
        md.append("")
    if per_q and split == "tune":
        best = max(per_q, key=lambda c: (sum(m["support_found5"] for _, m in per_q[c]), sum(m["support_found10"] for _, m in per_q[c])))
        worst = sorted(per_q[best], key=lambda qm: (qm[1]["coverage10"], qm[1]["support_found10"], qm[1]["support_found5"]))[:15]
        md += [f"## 15 worst tune misses ({best})", "", "| qid | question | support (writer) | anchor | top 5 retrieved | section-hit@10 | support@10 |", "|---|---|---|---|---|---|---|"]
        for q, m in worst:
            sh = lambda ids: ", ".join(i.split(":", 2)[2] for i in ids)
            nb = nbs[q["neighbourhood_id"]]
            md.append(f"| {q['qid']} | {q['question'][:100]} | {q['support_ids']} | {nb['anchor']} | {sh(m['ranked'][:5])} | {m['section_hit10']:.0f} | {m['support_found10']:.2f} |")
        md.append("")
    OUT_MD.write_text("\n".join(md))
    print("wrote", OUT_CSV.name, "and", OUT_MD.name)


if __name__ == "__main__":
    main()
