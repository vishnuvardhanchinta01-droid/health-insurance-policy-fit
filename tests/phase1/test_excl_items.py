#!/usr/bin/env python3
"""Phase 1, rules v1 (D1): every exclusion item is ONE chunk that starts at its own title line.

Permanent checks over the stored chunk files of all four policies:
  1. tail_of_item (an ExclNN code in the last two lines while the title is not in the text) is zero.
  2. ends_mid_sentence is zero, except chunks listed in KNOWN_SOURCE_TRUNCATION. Each entry must (a) still occur
     and (b) carry a reason: the exception list cannot go stale or grow silently.
  3. No exclusion chunk starts with a lowercase letter or with the tail of another item (a code at the start
     of its first line is the only place a code may be in the first line).
  4. The code-merge is minimal: Tata's chunks come out of the merge identical to before (guard against regressions).

Run from the project folder:  .venv/bin/python tests/phase1/test_excl_items.py
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "eval"))
sys.path.insert(0, str(ROOT / "scripts" / "phase1"))

import chunk_lint as L  # noqa: E402
from chunk_anchor import merge_code_lines  # noqa: E402

# The printed page has these words; the PDF text layer does not (pypdf, pdfplumber and pdfium all agree; checked on
# the rendered pages 2026-11-18). Not a chunking fault, so it is declared here instead of being hidden.
KNOWN_SOURCE_TRUNCATION = {
    "niva_reassure:wording:6.Excl16":
        "p25: the second line 'treatments, procedures or supplies that lack significant medical documentation to "
        "support their effectiveness.' is printed but missing from the text layer",
    "niva_reassure:wording:8.20":
        "p35: the second line 'Policy shall apply afresh for this enhanced limit or any benefit's enhanced sub-limit "
        "from the effective date of such enhancement.' is printed but missing from the text layer",
}


def load_all():
    return {p: [json.loads(l) for l in open(ROOT / "data" / "parsed" / "chunks" / f"{p}.jsonl")] for p in L.POLICIES}


def lint_all(allc):
    d = L.load_dictionary()
    freq = Counter(w for cs in allc.values() for c in cs for w in set(re.findall(r"[a-z]{4,}", c["text"].lower())))
    return {c["chunk_id"]: L.lint_chunk(c, d, freq)[0] for cs in allc.values() for c in cs}


def test_lint_flags():
    allc = load_all()
    flags = lint_all(allc)
    ok = True
    tails = sorted(i for i, f in flags.items() if "tail_of_item" in f)
    if tails:
        print("FAIL: tail_of_item chunks:", tails); ok = False
    ends = {i for i, f in flags.items() if "ends_mid_sentence" in f}
    unexpected = sorted(ends - set(KNOWN_SOURCE_TRUNCATION))
    stale = sorted(set(KNOWN_SOURCE_TRUNCATION) - ends)
    if unexpected:
        print("FAIL: ends_mid_sentence not declared:", unexpected); ok = False
    if stale:
        print("FAIL: declared truncation no longer occurs (remove it from the list):", stale); ok = False
    if any(len(r) < 40 for r in KNOWN_SOURCE_TRUNCATION.values()):
        print("FAIL: every declared truncation needs a reason"); ok = False
    if ok:
        print(f"[ok] tail_of_item = 0 and ends_mid_sentence = 0 across {sum(len(v) for v in allc.values())} chunks "
              f"({len(KNOWN_SOURCE_TRUNCATION)} declared source truncations, with reasons)")
    return ok


def test_exclusion_starts():
    ok = True
    for p, cs in load_all().items():
        for c in cs:
            if ".Excl" not in c["chunk_id"] or "~" in c["chunk_id"] and not c["chunk_id"].endswith("~1"):
                continue
            first = c["text"].strip().splitlines()[0]
            if first[:1].islower() and not re.match(r"^[ivxl]{1,4}\.\s", first):
                print(f"FAIL: {c['chunk_id']} starts mid-sentence: {first[:60]!r}"); ok = False
            code = re.search(r"Excl(\d+)", c["chunk_id"]).group(1)
            codes_in_text = {m for m in re.findall(r"Code[\s\-–]*Excl\s?(\d{1,2})", c["text"])}
            if codes_in_text - {code, code.lstrip("0")} and not re.search(r"Code[\s\-–]*Excl\s?" + code.lstrip("0"), c["text"]):
                print(f"FAIL: {c['chunk_id']} holds another item's code {codes_in_text}"); ok = False
            elif len({int(x) for x in codes_in_text}) > 1:
                print(f"FAIL: {c['chunk_id']} holds codes of several items {sorted(codes_in_text)}"); ok = False
    if ok:
        print("[ok] every exclusion chunk starts at its own item and holds exactly one code")
    return ok


def test_merge_is_minimal():
    lines = ["8. Excluded Providers: (Code- Excl11)", "Expenses incurred towards treatment", "9. Treatment for Alcoholism, drug or substance",
             "abuse or any addictive condition and", "consequences thereof. (Code- Excl12)", "10. Treatments received in heath hydros",
             "wholly or partly for domestic reasons. (Code-", "Excl13)", "(i) Pre-Existing Diseases: Code- Excl01", "6.3. 30-day waiting period (Code- Excl03):"]
    out = merge_code_lines(lines, minimal=True)
    ok = (len(out) == 6 and out[0] == lines[0] and out[1] == lines[1] and out[-2] == lines[-2] and out[-1] == lines[-1]
          and out[2].startswith("9. Treatment for Alcoholism") and out[2].endswith("(Code- Excl12):")
          and out[3].startswith("10. Treatments received") and out[3].endswith("(Code- Excl13):"))
    if not ok:
        print("FAIL: minimal merge misbehaves:", out)
    else:
        print("[ok] minimal merge: split items joined, items with the code on their first line left as extracted")
    return ok


if __name__ == "__main__":
    results = [test_merge_is_minimal(), test_lint_flags(), test_exclusion_starts()]
    sys.exit(0 if all(results) else 1)
