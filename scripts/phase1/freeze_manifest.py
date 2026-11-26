#!/usr/bin/env python3
"""Rules v1 freeze: record SHA-256 hashes of the chunking code and of the chunk files it produced.

Why: gold labels are chunk ids and the retriever is scored against them. If the chunker or a chunk file changes
silently, scores from before and after are not comparable. The manifest says exactly which code produced which chunks.

  .venv/bin/python scripts/phase1/freeze_manifest.py           write data/parsed/rules_v1_manifest.json
  .venv/bin/python scripts/phase1/freeze_manifest.py --check   recompute and compare; exit 1 and list every difference
"""
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
OUT = ROOT / "data" / "parsed" / "rules_v1_manifest.json"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def group(folder, pattern):
    return {str(p.relative_to(ROOT)): sha(p) for p in sorted((ROOT / folder).glob(pattern)) if p.is_file()}


def combined(d):
    return hashlib.sha256("".join(f"{k}:{v}\n" for k, v in sorted(d.items())).encode()).hexdigest()


def collect():
    scripts = group("scripts/phase1", "*.py")
    chunks = group("data/parsed/chunks", "*.jsonl")
    golden = group("tests/phase1/golden", "*.txt")
    return {
        "scripts_phase1": scripts,
        "scripts_phase1_combined_sha256": combined(scripts),
        "chunk_files": chunks,
        "chunk_files_combined_sha256": combined(chunks),
        "golden_section_trees": golden,
        "requirements_txt": {"requirements.txt": sha(ROOT / "requirements.txt")},
        "extractor_versions": json.loads((ROOT / "data" / "parsed" / "chunks" / "_build_info.json").read_text()),
    }


def main():
    now = collect()
    if "--check" in sys.argv:
        old = json.loads(OUT.read_text())
        bad = []
        for key in ("scripts_phase1", "chunk_files", "golden_section_trees", "requirements_txt"):
            for name in sorted(set(old[key]) | set(now[key])):
                if old[key].get(name) != now[key].get(name):
                    bad.append(f"{key}: {name} {'missing' if name not in now[key] else 'added' if name not in old[key] else 'changed'}")
        print("rules v1 manifest: " + ("OK, nothing changed" if not bad else f"{len(bad)} difference(s)"))
        for b in bad:
            print("  ", b)
        sys.exit(1 if bad else 0)
    manifest = {"rules_version": "v1", "frozen_on": str(date.today()),
                "what_changed_from_v0": "D1: exclusion items whose Excl code closes the item are merged into one heading line for Care, "
                                        "ReAssure and Aspire (chunk_anchor.py minimal mode). Tata, all CIS files unchanged. "
                                        "See docs/id_changes_v1.md.",
                **now}
    OUT.write_text(json.dumps(manifest, indent=1) + "\n")
    print(f"wrote {OUT.relative_to(ROOT)}: {len(now['scripts_phase1'])} scripts, {len(now['chunk_files'])} chunk files, "
          f"{len(now['golden_section_trees'])} golden files")


if __name__ == "__main__":
    main()
