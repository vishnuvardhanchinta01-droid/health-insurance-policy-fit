#!/usr/bin/env python3
"""Rules v1 (D1 fix): old chunk id -> new chunk id, and the automatic update of gold ids.

Compares data/parsed/chunks_pre_v1 (chunks before the fix) with data/parsed/chunks (after). Three kinds of change:
  removed       an old id that no longer exists; its words are found inside one or more new chunks
  added         a new id that did not exist; its words are found inside one old chunk
  text_changed  same id, different text (the id is stable, so gold labels stay valid, but the words moved)
Words are compared as sets (case-folded, letters and digits), a chunk "is inside" another when >= 80% of its words are.

Writes data/parsed/id_changes_v1.csv and docs/id_changes_v1.md, then rewrites every chunk id of a REMOVED chunk in
eval/gold_ceiling.csv and eval/synth_pilot.csv (only when exactly one new chunk holds the old text) and lists every gold
row that points at a text_changed chunk, so the owner can look at it.

Run:  .venv/bin/python scripts/phase1/id_changes_v1.py          (idempotent: a second run finds nothing to rewrite)
"""
import csv
import difflib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
OLD, NEW = ROOT / "data" / "parsed" / "chunks_pre_v1", ROOT / "data" / "parsed" / "chunks"
POLICIES = ["tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire"]
INSIDE = 0.8
ID_RE = re.compile(r"(?:tata_medicare_plus|care_classic|niva_reassure|niva_aspire):wording:[^;,\s\"]+")


def load(folder):
    out = {}
    for p in POLICIES:
        for line in open(folder / f"{p}.jsonl"):
            c = json.loads(line)
            out[c["chunk_id"]] = c
    return out


def words(text):
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def inside(small, big):
    return len(small & big) / len(small) if small else 0.0


def main():
    old, new = load(OLD), load(NEW)
    ow = {i: words(c["text"]) for i, c in old.items()}
    nw = {i: words(c["text"]) for i, c in new.items()}
    rows = []
    for i in sorted(set(old) - set(new)):
        homes = [j for j in new if inside(ow[i], nw[j]) >= INSIDE and j.split(":")[0] == i.split(":")[0]]
        rows.append(dict(kind="removed", old_id=i, new_id=";".join(sorted(homes)), words_before=old[i]["n_words"], words_after="",
                         note="its text is now the start of the new chunk" if len(homes) == 1 else "no single home"))
    for j in sorted(set(new) - set(old)):
        homes = [i for i in old if inside(nw[j], ow[i]) >= INSIDE and i.split(":")[0] == j.split(":")[0]]
        rows.append(dict(kind="added", old_id=";".join(sorted(homes)), new_id=j, words_before="", words_after=new[j]["n_words"],
                         note="new chunk; its text used to sit inside the old chunk(s) in old_id"))
    for i in sorted(set(old) & set(new)):
        if old[i]["text"] != new[i]["text"]:
            d = list(difflib.unified_diff(old[i]["text"].splitlines(), new[i]["text"].splitlines(), lineterm="", n=0))
            gone = [x[1:] for x in d if x.startswith("-") and not x.startswith("---")]
            came = [x[1:] for x in d if x.startswith("+") and not x.startswith("+++")]
            note = f"{len(gone)} line(s) out, {len(came)} in"
            if gone:
                note += f"; first line out: {gone[0][:70]!r}"
            if came:
                note += f"; first line in: {came[0][:70]!r}"
            rows.append(dict(kind="text_changed", old_id=i, new_id=i, words_before=old[i]["n_words"],
                             words_after=new[i]["n_words"], note=note))
    with open(ROOT / "data" / "parsed" / "id_changes_v1.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["kind", "old_id", "new_id", "words_before", "words_after", "note"])
        w.writeheader()
        w.writerows(rows)

    # ---- apply to the gold files
    remap = {r["old_id"]: r["new_id"] for r in rows if r["kind"] == "removed" and ";" not in r["new_id"] and r["new_id"]}
    changed_text = {r["old_id"] for r in rows if r["kind"] == "text_changed"}
    report = []
    for name in ("gold_ceiling.csv", "synth_pilot.csv"):
        path = ROOT / "eval" / name
        with open(path, newline="") as f:
            rd = csv.DictReader(f)
            fields, data = rd.fieldnames, list(rd)
        n_rewritten, flagged = 0, []
        for row in data:
            for col in fields:
                val = row[col]
                if not val or "wording:" not in val:
                    continue
                def sub(m):
                    nonlocal n_rewritten
                    if m.group(0) in remap:
                        n_rewritten += 1
                        return remap[m.group(0)]
                    return m.group(0)
                row[col] = ID_RE.sub(sub, val)
            ids = set(ID_RE.findall(" ".join(row.values())))
            for i in ids & changed_text:
                flagged.append((row.get("qid", ""), i))
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(data)
        report.append((name, len(data), n_rewritten, flagged))

    # ---- markdown
    md = ["# Chunk id changes, rules v1 (D1 fix)", "",
          "Generated by `scripts/phase1/id_changes_v1.py` from `data/parsed/chunks_pre_v1` (before) and `data/parsed/chunks` (after); "
          "machine-readable copy: `data/parsed/id_changes_v1.csv`. Tata's wording and all four CIS files are byte-identical to before.", "",
          f"Chunks: " + ", ".join(f"{p} {sum(1 for i in old if i.startswith(p + ':'))} -> {sum(1 for i in new if i.startswith(p + ':'))}" for p in POLICIES), ""]
    for kind, title, cols in (("removed", "Removed ids (the text now lives in the new id)", "old id | new id | words before"),
                              ("added", "Added ids (the text used to sit inside the old id)", "new id | was inside old id | words"),
                              ("text_changed", "Same id, different text (the id is stable)", "id | words before -> after | what moved")):
        sel = [r for r in rows if r["kind"] == kind]
        md += [f"## {title} ({len(sel)})", "", "| " + cols.replace(" | ", " | ") + " |", "|---|---|---|"]
        for r in sel:
            if kind == "removed":
                md.append(f"| `{r['old_id']}` | `{r['new_id']}` | {r['words_before']} |")
            elif kind == "added":
                md.append(f"| `{r['new_id']}` | `{r['old_id']}` | {r['words_after']} |")
            else:
                md.append(f"| `{r['old_id']}` | {r['words_before']} -> {r['words_after']} | {r['note']} |")
        md.append("")
    md += ["## Gold files", ""]
    for name, n, rew, flagged in report:
        md.append(f"- `eval/{name}`: {n} rows, {rew} chunk id(s) rewritten automatically (removed ids with exactly one new home).")
        for q, i in flagged:
            md.append(f"  - row {q or '(no qid)'} points at `{i}`, whose text changed (id stable): check the row still fits.")
    md.append("")
    (ROOT / "docs" / "id_changes_v1.md").write_text("\n".join(md))
    print({k: sum(r["kind"] == k for r in rows) for k in ("removed", "added", "text_changed")})
    for name, n, rew, flagged in report:
        print(f"{name}: {n} rows, rewritten {rew}, rows on text-changed chunks: {flagged}")


if __name__ == "__main__":
    main()
