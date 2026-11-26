#!/usr/bin/env python3
"""Run the first baseline systems on eval/questions.csv.

  A = the model alone, no documents.
  B = the policy documents pasted into the prompt (long context).

Run from the project folder with ANTHROPIC_API_KEY set:
    python scripts/run_baseline.py --system A
    python scripts/run_baseline.py --system B --runs 3
    python scripts/run_baseline.py --system A --limit 3      # quick test
    python scripts/run_baseline.py --system B --dry-run      # show token estimates, call nothing

Results are written to eval/baseline_runs/<system>_run<N>_<timestamp>.jsonl.
The prompts below are part of the experiment: change them only on purpose and note it in log.md.
"""
import argparse
import csv
import json
import logging
import os
import sys
import time
from datetime import datetime
from pathlib import Path

for _name in ("pypdf", "fontTools"):
    logging.getLogger(_name).setLevel(logging.ERROR)

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS = ROOT / "eval" / "questions.csv"
OUTDIR = ROOT / "eval" / "baseline_runs"
DEFAULT_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5-5")
MAX_CONTEXT_TOKENS = 150_000  # rough guard; documents beyond this are cut and flagged

SYSTEM_A = (
    "You answer questions about Indian health insurance policies. Answer from what you know. "
    "If you are not sure of a specific figure, clause or term, say so instead of guessing. "
    "Keep the answer under 150 words."
)
SYSTEM_B = (
    "You answer questions about Indian health insurance policies using only the documents provided. "
    "Cite the document name and page, for example [cis_max.pdf p3]. "
    "If the documents do not state the answer, say 'Not stated in the documents'. "
    "When asked for amounts, show the arithmetic step by step. Keep the answer under 200 words."
)


def est_tokens(text):
    return len(text) // 4  # rough: about 4 characters per token


def file_text(path):
    if path.suffix.lower() == ".pdf":
        from pypdf import PdfReader
        try:
            reader = PdfReader(str(path))
            return "\n".join(f"[page {i}]\n{(p.extract_text() or '')}" for i, p in enumerate(reader.pages, 1))
        except Exception as e:
            print(f"   skipping unreadable PDF {path.name}: {e}")
            return ""
    return path.read_bytes().decode("utf-8", errors="ignore")


def load_policy_text(raw, policy_id, cache):
    if policy_id in cache:
        return cache[policy_id]
    parts = []
    pdir = raw / policy_id
    if pdir.is_dir():
        for f in sorted(pdir.iterdir()):
            if f.is_file() and not f.name.startswith("."):
                t = file_text(f)
                if t.strip():
                    parts.append(f"=== DOCUMENT: {policy_id}/{f.name} ===\n{t}")
    cache[policy_id] = "\n\n".join(parts)
    return cache[policy_id]


def build_context(raw, policies, cache):
    parts, missing = [], []
    for pid in policies:
        t = load_policy_text(raw, pid, cache)
        (parts if t else missing).append(t if t else pid)
    ctx = "\n\n".join(parts)
    truncated = False
    if est_tokens(ctx) > MAX_CONTEXT_TOKENS:
        ctx = ctx[: MAX_CONTEXT_TOKENS * 4]
        truncated = True
    return ctx, missing, truncated


def ask(client, model, system, user, max_tokens=900):
    last = ""
    for attempt in range(4):
        try:
            msg = client.messages.create(
                model=model, max_tokens=max_tokens, system=system,
                messages=[{"role": "user", "content": user}],
            )
            text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
            return text, msg.usage.input_tokens, msg.usage.output_tokens, ""
        except Exception as e:
            last = str(e)
            wait = 5 * 2 ** attempt
            print(f"   error: {last[:120]} ... retrying in {wait}s")
            time.sleep(wait)
    return "", 0, 0, last


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--system", choices=["A", "B"], required=True)
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--limit", type=int, default=0, help="only the first N questions")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--raw", default=str(ROOT / "data" / "raw"), help="folder with data/raw/<policy_id>/ files")
    ap.add_argument("--dry-run", action="store_true", help="print token estimates and exit")
    ap.add_argument("--yes", action="store_true", help="do not ask before spending tokens")
    args = ap.parse_args()

    raw = Path(args.raw)
    with open(QUESTIONS, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if args.limit:
        rows = rows[: args.limit]

    cache, jobs, total_in = {}, [], 0
    for r in rows:
        policies = [p for p in r["policies"].split(";") if p]
        if args.system == "A":
            system, user, ctx_tokens, flags = SYSTEM_A, r["question"], 0, {}
        else:
            ctx, missing, truncated = build_context(raw, policies, cache)
            if missing:
                print(f"question {r['id']}: no documents found for {', '.join(missing)}; skipped")
                continue
            system = SYSTEM_B
            user = f"{ctx}\n\n---\nQuestion: {r['question']}"
            ctx_tokens, flags = est_tokens(ctx), {"truncated": truncated}
        total_in += ctx_tokens + est_tokens(r["question"])
        jobs.append((r, system, user, ctx_tokens, flags))

    print(f"{len(jobs)} questions x {args.runs} run(s) with model {args.model}")
    print(f"estimated input tokens: about {total_in * args.runs:,}")
    if args.dry_run or not jobs:
        return
    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("ANTHROPIC_API_KEY is not set. Create a key at platform.claude.com/settings/keys, then: export ANTHROPIC_API_KEY=...")
    if not args.yes and input("Continue and spend these tokens? [y/N] ").strip().lower() != "y":
        return
    try:
        import anthropic
    except ImportError:
        sys.exit("The anthropic package is missing. Run:  pip install -r requirements.txt")
    client = anthropic.Anthropic()

    OUTDIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    for run in range(1, args.runs + 1):
        out = OUTDIR / f"{args.system}_run{run}_{stamp}.jsonl"
        n_err = tok_in = tok_out = 0
        with open(out, "w", encoding="utf-8") as fh:
            for r, system, user, ctx_tokens, flags in jobs:
                print(f"run {run} question {r['id']} ({r['type']}) ...")
                answer, i, o, err = ask(client, args.model, system, user)
                n_err += bool(err)
                tok_in += i
                tok_out += o
                fh.write(json.dumps({
                    "id": r["id"], "type": r["type"], "system": args.system, "run": run,
                    "model": args.model, "answer": answer, "input_tokens": i, "output_tokens": o,
                    "context_tokens_est": ctx_tokens, "error": err,
                    "timestamp": datetime.now().isoformat(timespec="seconds"), **flags,
                }, ensure_ascii=False) + "\n")
        print(f"run {run}: wrote {out.relative_to(ROOT)}  errors={n_err}  tokens in={tok_in:,} out={tok_out:,}")


if __name__ == "__main__":
    main()
