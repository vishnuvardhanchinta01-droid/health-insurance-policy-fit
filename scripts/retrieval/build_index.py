#!/usr/bin/env python3
"""Phase 2, build: embed every passage (both text variants) and store the matrices. No question is scored here.

Output data/index/dense_<variant>.npz: vecs (one row per WINDOW), win_passage (passage index of each row), passage_ids.
Run:  .venv/bin/python scripts/retrieval/build_index.py      (CPU; the model is downloaded once into the Hugging Face cache)
"""
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from corpus import ROOT, load_passages, passage_text  # noqa: E402
from dense import Dense, MAX_TOKENS  # noqa: E402


def main():
    t0 = time.time()
    passages = load_passages()
    d = Dense()
    out_dir = ROOT / "data" / "index"
    out_dir.mkdir(parents=True, exist_ok=True)
    for variant, prefix in (("plain", False), ("prefix", True)):
        texts, owner = [], []
        n_long = 0
        for i, p in enumerate(passages):
            ws = d.windows(passage_text(p, prefix))
            n_long += len(ws) > 1
            texts += ws
            owner += [i] * len(ws)
        vecs = d.encode(texts)
        np.savez(out_dir / f"dense_{variant}.npz", vecs=vecs, win_passage=np.array(owner), passage_ids=np.array([p["passage_id"] for p in passages]))
        print(f"{variant}: {len(passages)} passages -> {len(texts)} windows ({n_long} passages split, limit {MAX_TOKENS} tokens), {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
