#!/usr/bin/env python3
"""Phase 2 scoring. WRITTEN, NOT RUN until the owner says the evidence sets are confirmed.

Protocol (the order is enforced by this script):
  1. --split tune        all configs; compare; the owner/assistant picks ONE config and writes the line
                         "PHASE2 FROZEN CONFIG: <name>" into log.md
  2. --split held_out    only the frozen config, only once (recorded in eval/phase2_runs.json)
  3. --split realistic   only the frozen config, only once; the 20 realistic questions have no gold evidence, so they get no recall:
                         the script writes the retrieved top 5 per policy (eval/phase2_realistic_top5.csv) for reading, and top-1 scores

Which questions are scored: type answerable, set evidence or multichunk, validator accepted (or owner ok in eval/evidence_confirm_v1.csv);
questions the owner called "bad question" are dropped; a question with evidence_status needs_more_chunks and no owner_needed_ids is dropped.
Gold evidence = owner_needed_ids when the owner filled them in, else the question's evidence_ids. Evidence is compared at PARENT CHUNK level.
Per answerable question: recall@5, recall@10 (share of the gold chunks found in the top k), all-found@5, all-found@10, MRR of the anchor
(anchor = first original evidence id, reciprocal rank in the top 10, 0 when absent).
Groups: all, policy, style, anchor text quality (ocr = Tata's OCR chunks), set size (single / multi). Not-stated: top-1 score only.

Run:  .venv/bin/python scripts/eval/score_phase2.py --split tune [--configs all|<name>,<name>]
"""
import argparse
import csv
import itertools
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "retrieval"))
from search import Config, Searcher  # noqa: E402

RESULTS_CSV, RESULTS_MD = ROOT / "eval/phase2_results.csv", ROOT / "eval/phase2_results.md"
RUNS = ROOT / "eval/phase2_runs.json"
FIELDS = ["split", "config", "group_type", "group", "n", "recall5", "recall10", "all5", "all10", "mrr_anchor"]
ALL_CONFIGS = [Config(r, p, e, par) for r, p, e, par in itertools.product(("bm25", "dense", "hybrid"), (False, True), (False, True), (True, False))]


def full(pol, i):
    return i if ":" in i else f"{pol}:wording:{i}"


def load_questions():
    q = list(csv.DictReader(open(ROOT / "eval/questions_v1.csv")))
    chunks = {}
    for pol in ("tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire"):
        for line in open(ROOT / "data/parsed/chunks" / f"{pol}.jsonl"):
            c = json.loads(line)
            chunks[c["chunk_id"]] = c
    owner = {}
    path = ROOT / "eval/evidence_confirm_v1.csv"
    if path.exists():
        for r in csv.DictReader(open(path)):
            owner[r["qid"]] = (r["owner_verdict (ok / bad question / bad chunk set)"].strip(), r["owner_needed_ids"].strip())
    return q, chunks, owner


def gold_for(r, owner):
    v, ids = owner.get(r["qid"], ("", ""))
    if v == "bad question":
        return None
    if ids:
        return [full(r["policy_id"], i.strip()) for i in ids.replace(",", ";").split(";") if i.strip()]
    if r["evidence_status"] == "needs_more_chunks":
        return None
    if r["validator_verdict"] != "accepted" and v != "ok":
        return None
    return [i for i in r["evidence_ids"].split(";") if i]


def metrics(ranked, gold, anchor):
    r5, r10 = set(ranked[:5]), set(ranked[:10])
    rank = ranked[:10].index(anchor) + 1 if anchor in ranked[:10] else 0
    return dict(recall5=len(r5 & set(gold)) / len(gold), recall10=len(r10 & set(gold)) / len(gold),
                all5=float(set(gold) <= r5), all10=float(set(gold) <= r10), mrr_anchor=1 / rank if rank else 0.0)


def aggregate(rows, split, cfg_name):
    groups = defaultdict(list)
    for m in rows:
        for gt, g in (("all", "all"), ("policy", m["policy_id"]), ("style", m["style"]), ("anchor_quality", "ocr" if m["ocr"] else "non_ocr"),
                      ("set_size", "multi" if m["n_gold"] > 1 else "single")):
            groups[(gt, g)].append(m)
    out = []
    for (gt, g), ms in sorted(groups.items()):
        out.append(dict(split=split, config=cfg_name, group_type=gt, group=g, n=len(ms),
                        **{k: round(sum(m[k] for m in ms) / len(ms), 3) for k in ("recall5", "recall10", "all5", "all10", "mrr_anchor")}))
    return out


def top1_score(searcher, query, pol, cfg):
    r = searcher.passage_ranking(query, pol, cfg)
    return r[0][1] if r else 0.0


def check_protocol(split, cfg_names):
    runs = json.load(open(RUNS)) if RUNS.exists() else {}
    if split == "tune":
        return runs
    log = (ROOT / "log.md").read_text()
    frozen = [l.split("FROZEN CONFIG:")[1].strip() for l in log.splitlines() if "PHASE2 FROZEN CONFIG:" in l]
    if not frozen:
        sys.exit("refused: no 'PHASE2 FROZEN CONFIG: <name>' line in log.md. Run the tune split first and freeze one config.")
    if cfg_names != [frozen[-1]]:
        sys.exit(f"refused: {split} may only be run with the frozen config {frozen[-1]!r}")
    if split in runs:
        sys.exit(f"refused: {split} was already run ({runs[split]}). It is used once.")
    return runs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["tune", "held_out", "realistic"], required=True)
    ap.add_argument("--configs", default="all")
    a = ap.parse_args()
    cfgs = ALL_CONFIGS if a.configs == "all" else [c for c in ALL_CONFIGS if c.name in a.configs.split(",")]
    if not cfgs or (a.configs != "all" and len(cfgs) != len(a.configs.split(","))):
        sys.exit("unknown config name; names look like hybrid|plain|noexp|parent")
    runs = check_protocol(a.split, [c.name for c in cfgs])
    questions, chunks, owner = load_questions()
    searcher = Searcher(dense=any(c.retriever != "bm25" for c in cfgs))
    if a.split == "realistic":
        return run_realistic(searcher, cfgs[0], questions, chunks, runs)

    scored, ns = [], []
    for r in questions:
        if r["split"] != a.split or r["set"] == "realistic":
            continue
        if r["type"] == "not_stated":
            ns.append(r)
            continue
        gold = gold_for(r, owner)
        if gold:
            anchor = r["evidence_ids"].split(";")[0] if r["evidence_ids"].split(";")[0] in gold else gold[0]
            scored.append(dict(qid=r["qid"], policy_id=r["policy_id"], style=r["style"], question=r["question"], gold=gold, anchor=anchor,
                               n_gold=len(gold), ocr=chunks[anchor]["text_quality"] == "ocr"))
    print(f"{a.split}: {len(scored)} answerable questions scored, {len(ns)} not-stated, {len(cfgs)} configs")
    result_rows, per_q, ns_rows = [], {}, []
    for cfg in cfgs:
        ms = []
        for s in scored:
            ranked = searcher.search(s["question"], s["policy_id"], cfg, k=10)
            m = dict(s, **metrics(ranked, s["gold"], s["anchor"]), ranked=ranked)
            ms.append(m)
        per_q[cfg.name] = ms
        result_rows += aggregate(ms, a.split, cfg.name)
        for r in ns:
            ns_rows.append(dict(split=a.split, config=cfg.name, group_type="not_stated_top1", group=r["qid"], n=1,
                                recall5=round(top1_score(searcher, r["question"], r["policy_id"], cfg), 4), recall10="", all5="", all10="", mrr_anchor=""))
        if cfg.retriever == "hybrid":      # the RRF score is always about 0.03, so also give the raw component scores
            for comp in ("bm25", "dense"):
                c2 = Config(comp, cfg.prefix, False, True)
                for r in ns:
                    ns_rows.append(dict(split=a.split, config=cfg.name, group_type=f"not_stated_top1_{comp}", group=r["qid"], n=1,
                                        recall5=round(top1_score(searcher, r["question"], r["policy_id"], c2), 4), recall10="", all5="", all10="", mrr_anchor=""))
                v = [top1_score(searcher, s["question"], s["policy_id"], c2) for s in scored]
                ns_rows.append(dict(split=a.split, config=cfg.name, group_type=f"answerable_top1_mean_{comp}", group="all", n=len(v),
                                    recall5=round(sum(v) / max(1, len(v)), 4), recall10="", all5="", all10="", mrr_anchor=""))
        ans_top1 = [top1_score(searcher, s["question"], s["policy_id"], cfg) for s in scored]
        ns_rows.append(dict(split=a.split, config=cfg.name, group_type="answerable_top1_mean", group="all", n=len(ans_top1),
                            recall5=round(sum(ans_top1) / max(1, len(ans_top1)), 4), recall10="", all5="", all10="", mrr_anchor=""))
    write_outputs(a.split, cfgs, result_rows + ns_rows, per_q)
    runs[a.split] = {"configs": [c.name for c in cfgs]} if a.split != "tune" else runs.get("tune", {"configs": []})
    json.dump(runs, open(RUNS, "w"), indent=1)


def run_realistic(searcher, cfg, questions, chunks, runs):
    rows = []
    for r in questions:
        if r["set"] != "realistic":
            continue
        for pol in r["policy_id"].split(";"):
            ranked = searcher.search(r["question"], pol, cfg, k=5)
            rows.append(dict(qid=r["qid"], type=r["type"], policy_id=pol, question=r["question"], top1_score=round(top1_score(searcher, r["question"], pol, cfg), 4),
                             top5=" | ".join(f"{i.split(':', 2)[2]} ({chunks[i]['title'][:30]})" for i in ranked)))
    with open(ROOT / "eval/phase2_realistic_top5.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    runs["realistic"] = {"configs": [cfg.name]}
    json.dump(runs, open(RUNS, "w"), indent=1)
    print(len(rows), "rows written to eval/phase2_realistic_top5.csv")


def write_outputs(split, cfgs, new_rows, per_q):
    old = [r for r in csv.DictReader(open(RESULTS_CSV))] if RESULTS_CSV.exists() else []
    keep = [r for r in old if not (r["split"] == split and r["config"] in {c.name for c in cfgs})]
    rows = keep + [{k: r.get(k, "") for k in FIELDS} for r in new_rows]
    with open(RESULTS_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    md = ["# Phase 2 results (generated by scripts/eval/score_phase2.py)", "",
          "Recall is at parent-chunk level. all@k = every gold chunk of the question is in the top k. MRR = reciprocal rank of the anchor chunk in the top 10.", ""]
    for sp in ("tune", "held_out"):
        sel = [r for r in rows if r["split"] == sp and r["group_type"] == "all"]
        if not sel:
            continue
        md += [f"## {sp}: all configs (overall)", "", "| config | n | recall@5 | recall@10 | all@5 | all@10 | MRR |", "|---|---|---|---|---|---|---|"]
        for r in sorted(sel, key=lambda r: (-float(r["all10"]), -float(r["recall5"]))):
            md.append(f"| {r['config']} | {r['n']} | {r['recall5']} | {r['recall10']} | {r['all5']} | {r['all10']} | {r['mrr_anchor']} |")
        md.append("")
        best = max(sel, key=lambda r: (float(r["all10"]), float(r["recall5"])))["config"]
        for cname in dict.fromkeys([best, "hybrid|plain|noexp|parent"]):
            part = [r for r in rows if r["split"] == sp and r["config"] == cname and r["group_type"] in ("policy", "style", "anchor_quality", "set_size")]
            if not part:
                continue
            md += [f"### {sp}: {cname} by group", "", "| group | n | recall@5 | recall@10 | all@5 | all@10 | MRR |", "|---|---|---|---|---|---|---|"]
            md += [f"| {r['group_type']}={r['group']} | {r['n']} | {r['recall5']} | {r['recall10']} | {r['all5']} | {r['all10']} | {r['mrr_anchor']} |" for r in part]
            md.append("")
        ns = [r for r in rows if r["split"] == sp and r["config"] == best and r["group_type"].startswith(("not_stated_top1", "answerable_top1_mean"))]
        if ns:
            md += [f"### {sp}: top-1 score, {best} (not-stated questions vs the mean over answerable ones)", "", "| item | top-1 score |", "|---|---|"]
            md += [f"| {r['group_type']} {r['group']} | {r['recall5']} |" for r in ns]
            md.append("")
    if per_q and split == "tune":
        cname = max((c for c in per_q), key=lambda c: (sum(m["all10"] for m in per_q[c]), sum(m["recall5"] for m in per_q[c])))
        worst = sorted(per_q[cname], key=lambda m: (m["recall10"], -(m["mrr_anchor"] == 0), m["recall5"], m["mrr_anchor"]))[:15]
        md += [f"## 15 worst misses on tune ({cname})", "", "| qid | policy | question | gold | top 5 retrieved | recall@10 |", "|---|---|---|---|---|---|"]
        for m in worst:
            sh = lambda ids: ", ".join(i.split(":", 2)[2] for i in ids)
            md.append(f"| {m['qid']} | {m['policy_id']} | {m['question'][:110]} | {sh(m['gold'])} | {sh(m['ranked'][:5])} | {m['recall10']:.2f} |")
        md.append("")
    RESULTS_MD.write_text("\n".join(md))
    print("wrote", RESULTS_CSV.name, "and", RESULTS_MD.name)


if __name__ == "__main__":
    main()
