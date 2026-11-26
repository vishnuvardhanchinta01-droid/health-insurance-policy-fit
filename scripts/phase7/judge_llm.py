#!/usr/bin/env python3
"""Judge v2 through the LLM client (JUDGE_PROVIDER, default a different family from the answerer). Reuses scripts/round2/judge_v2.py for batching and collecting,
so the prompt (judge_v2.md), the items and the output columns are the same as for the Claude-agent judge.
  judge --run NAME --answers CSV --label LABEL [--questions CSV --nbs JSONL]     -> rows in eval/phase7/judgements_gemini.csv (run = g_NAME)
  calib                                                                          -> the 30-item calibration set, prints x/30 and invented flagged
  agree --pairs NAME:OLDRUN ...                                                  -> percent agreement, Cohen's kappa, per-class numbers; disagreements csv
"""
import argparse, csv, json, os, re, sys
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
for sub in ("round2", "llm"):
    sys.path.insert(0, str(ROOT / "scripts" / sub))
import client
import judge_v2 as J
from r2common import IO, VERDICTS, questions

TAG = os.environ.get("JUDGE_TAG", "")           # e.g. haiku: separate run folders and judgements_<tag>.csv, so a new judge never reuses another judge's outputs
OUT = ROOT / (f"eval/phase7/judgements_{TAG}.csv" if TAG else "eval/phase7/judgements_gemini.csv")
RUNP = f"g{'_' + TAG if TAG else ''}_"
GOLD = IO / "calib" / "gold.json"
SYS_TAIL = "\n\nReply with ONE JSON object (no file, no markdown) shaped {\"<id>\": {\"verdict\": \"...\", \"unsupported_addition\": true|false, \"extra_but_supported\": [\"...\"], \"reason\": \"...\"}, ...} with every id of the batch and nothing else."


def judge_model():
    """env JUDGE_MODEL, else the default Flash-class model that answered in time (gemini-3.8-flash and 3.5/3.6/3.7 were overloaded: 503 or timeouts, 2026-11-19)."""
    return os.environ.get("JUDGE_MODEL") or "gemini-3.1-flash-lite"


def judge_provider():
    return os.environ.get("JUDGE_PROVIDER") or "gemini"


J.PER = int(os.environ.get("JUDGE_PER", 8))     # items per judge call (5 to 10; shuffled by prepare, no system names in the items)


def _stop(run, d, why):
    """Budget or limit reached: results of finished batches are already on disk; collect them, say what is done and left, stop."""
    batches = sorted(d.glob("jbatch_*.json"))
    done = [b for b in batches if (d / b.name.replace("jbatch", "jout")).exists()]
    n = lambda bs: sum(len(json.load(open(b))["items"]) for b in bs)
    J.collect(run, str(OUT))
    print(f"STOPPED ({why}). {run}: {n(done)} items done, {n(batches) - n(done)} remain ({len(batches) - len(done)} batches). "
          f"uncached claude_cli calls so far {client.cli_count()} of budget {client.cli_budget()}. Raise LLM_MAX_CALLS (or check /usage) and rerun the same command: finished batches are not repeated.", flush=True)
    sys.exit(3)


def judge_run(name, answers_csv, label, qpath="eval/questions_v2.csv", npath="eval/neighbourhoods_v2.jsonl"):
    run = f"{RUNP}{name}"
    J.prepare(run, answers_csv, qpath, npath, label)
    d = IO / f"{run}_j2"
    for bf in sorted(d.glob("jbatch_*.json")):
        out = d / bf.name.replace("jbatch", "jout")
        if out.exists():
            continue
        b = json.load(open(bf))
        instr = re.sub(r"\n*Write ONE JSON file.*", "", b["instructions"], flags=re.S) + SYS_TAIL
        try:
            res = client.generate(instr, json.dumps(b["items"], ensure_ascii=False, indent=1), json_schema={"type": "object"}, provider=judge_provider(), model=judge_model())
        except client.BudgetReached as e:
            _stop(run, d, "call budget")
        except client.LimitReached as e:
            _stop(run, d, "claude usage limit")
        missing = [k for k in b["items"] if k not in res]
        if missing:       # one repair call for ids the judge skipped
            raise client.LLMError(f"judge skipped ids {missing}")
        json.dump(res, open(out, "w"), indent=1)
    J.collect(run, str(OUT))
    return run


def calib():
    run = judge_run("calib", "eval/round2/answers_calib.csv", "calib", "eval/round2/questions_calib.csv", "eval/neighbourhoods_v2.jsonl")
    gold = json.load(open(GOLD))
    j = {r["qid"]: r for r in csv.DictReader(open(OUT)) if r["run"] == run}
    ok = sum(j[i]["verdict"] == g["verdict"] for i, g in gold.items())
    inv = [i for i, g in gold.items() if g["unsupported"]]
    flagged = sum(j[i]["unsupported_addition"] == "True" for i in inv)
    fp = [i for i, g in gold.items() if not g["unsupported"] and j[i]["unsupported_addition"] == "True"]
    print(f"calibration (judge provider {judge_provider()}): verdict agreement {ok}/30; invented sentences flagged {flagged}/{len(inv)}; false unsupported flags {len(fp)} {fp}")
    for i, g in gold.items():
        if j[i]["verdict"] != g["verdict"] or (g["unsupported"] and j[i]["unsupported_addition"] != "True"):
            print(" MISS", i, g["role"], "gold", g["verdict"], "got", j[i]["verdict"], j[i]["unsupported_addition"], "|", j[i]["reason"][:140])
    return ok, flagged, len(inv)


def kappa(a, b):
    n = len(a); po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(a) | set(b)) / n / n
    return po, (po - pe) / (1 - pe) if pe < 1 else 1.0


def agree(pairs):
    old = {(r["run"], r["qid"]): r for r in csv.DictReader(open(ROOT / "eval/round2/judgements_r2.csv"))}
    new = {(r["run"], r["qid"]): r for r in csv.DictReader(open(OUT))}
    A, B, dis = [], [], []
    for name, oldrun in pairs:
        for (run, qid), r in new.items():
            if run != f"{RUNP}{name}":
                continue
            o = old[(oldrun, qid)]
            A.append(o["verdict"]); B.append(r["verdict"])
            if o["verdict"] != r["verdict"]:
                dis.append(dict(set=name, qid=qid, claude_agent_judge=o["verdict"], second_family_judge=r["verdict"], claude_reason=o["reason"], second_reason=r["reason"]))
    po, k = kappa(A, B)
    print(f"n={len(A)} agreement {po:.1%} kappa {k:.3f}")
    for v in VERDICTS:
        both = sum(a == v and b == v for a, b in zip(A, B)); either = sum(a == v or b == v for a, b in zip(A, B))
        print(f"  {v:18} old={A.count(v):3} new={B.count(v):3} both={both:3} agree-when-either={both}/{either}")
    ua = sum(old[(oldrun, q)]["unsupported_addition"] == "True" for name, oldrun in pairs for (run, q) in new if run == f"{RUNP}{name}")
    ub = sum(r["unsupported_addition"] == "True" for (run, q), r in new.items() if run in {f"{RUNP}{n}" for n, _ in pairs})
    print(f"  unsupported_addition flagged: old judge {ua}, new judge {ub}")
    with open(ROOT / "eval/phase7/judge_disagreements.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["set", "qid", "claude_agent_judge", "second_family_judge", "claude_reason", "second_reason"]); w.writeheader(); w.writerows(dis)
    return len(A), po, k


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd"); ap.add_argument("--run"); ap.add_argument("--answers", default="eval/round2/answers_r2.csv"); ap.add_argument("--label")
    ap.add_argument("--questions", default="eval/questions_v2.csv"); ap.add_argument("--nbs", default="eval/neighbourhoods_v2.jsonl"); ap.add_argument("--pairs", nargs="*", default=[])
    a = ap.parse_args()
    client.set_run("judge_" + a.cmd)
    if a.cmd == "judge":
        judge_run(a.run, a.answers, a.label or a.run, a.questions, a.nbs)
    elif a.cmd == "calib":
        calib()
    else:
        agree([tuple(p.split(":")) for p in a.pairs])
