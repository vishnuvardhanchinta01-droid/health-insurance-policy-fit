#!/usr/bin/env python3
"""Round 2: verify FROZEN_v2.json (hashes of the frozen inputs). Prints OK or FAIL per item; exit code 1 on any FAIL."""
import hashlib, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
f = json.load(open(ROOT / "eval/round2/FROZEN_v2.json"))
bad = 0
for path, want in f["sha256"].items():
    got = hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
    ok = got == want; bad += not ok
    print("OK  " if ok else "FAIL", path)
print("config:", f["config"], "| prompt:", f["answer_prompt"], "| reranker adopted:", f["reranker_adopted"])
sys.exit(1 if bad else 0)
