#!/usr/bin/env python3
"""Rules v1.1 freeze: SHA-256 of the index-time code, its tests and the files it produces.

Rules v1 (scripts/phase1/freeze_manifest.py) froze the chunker and the chunk files. v1.1 sits on top: the cross-reference graph
and the passages are built FROM those chunks, so v1.1 records the hash of the v1 manifest it was built on, plus
  scripts/index/*.py, tests/index/*.py, data/parsed/xref_edges.csv, data/parsed/passages.jsonl.
v1.1 does not change a chunk id. If rules v1 changes, v1.1 must be rebuilt.

  .venv/bin/python scripts/index/freeze_index_manifest.py           write data/parsed/rules_v1_1_manifest.json
  .venv/bin/python scripts/index/freeze_index_manifest.py --check   recompute and compare; exit 1 and list every difference
"""
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
OUT = ROOT / "data" / "parsed" / "rules_v1_1_manifest.json"
V1 = ROOT / "data" / "parsed" / "rules_v1_manifest.json"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def collect():
    groups = {
        "scripts_index": {str(p.relative_to(ROOT)): sha(p) for p in sorted((ROOT / "scripts/index").glob("*.py"))},
        "tests_index": {str(p.relative_to(ROOT)): sha(p) for p in sorted((ROOT / "tests/index").glob("*.py"))},
        "index_outputs": {f"data/parsed/{n}": sha(ROOT / "data" / "parsed" / n) for n in ("xref_edges.csv", "passages.jsonl")},
        "built_on_rules_v1_manifest": {"data/parsed/rules_v1_manifest.json": sha(V1)},
    }
    return groups


def main():
    now = collect()
    if "--check" in sys.argv:
        old = json.loads(OUT.read_text())
        bad = []
        for key in now:
            for name in sorted(set(old[key]) | set(now[key])):
                if old[key].get(name) != now[key].get(name):
                    bad.append(f"{key}: {name} {'missing' if name not in now[key] else 'added' if name not in old[key] else 'changed'}")
        print("rules v1.1 manifest: " + ("OK, nothing changed" if not bad else f"{len(bad)} difference(s)"))
        for b in bad:
            print("  ", b)
        sys.exit(1 if bad else 0)
    manifest = {"rules_version": "v1.1", "frozen_on": str(date.today()),
                "what_is_new_vs_v1": "index-time structures on top of the v1 chunks: cross-reference graph (annexure edges resolve to "
                                     "the chunk holding the named list, else status external_not_in_corpus) and item-level passages. "
                                     "No chunk id changes.", **now}
    OUT.write_text(json.dumps(manifest, indent=1) + "\n")
    print(f"wrote {OUT.relative_to(ROOT)}: {len(now['scripts_index'])} scripts, {len(now['tests_index'])} tests, {len(now['index_outputs'])} outputs")


if __name__ == "__main__":
    main()
