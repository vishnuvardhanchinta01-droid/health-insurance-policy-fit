#!/usr/bin/env python3
"""B1: cross-reference graph between chunks of the same policy (index-time structure, chunk ids unchanged).

Many questions need more than one chunk: a clause says "all the provisions stated under Clause 3.1.4 hold" or "the
conditions in the general definitions (Section 1)". A retriever that returns only the clause misses the half that
answers the question. This script finds such pointers by pattern and resolves them to chunk ids INSIDE the same
policy. It never guesses across policies and never calls an LLM.

Patterns (whitespace and line breaks are normalised first):
  Clause 3.1.4 / Clauses 3.1.1, 3.1.2 and 3.1.3     -> chunk id "3.1.4" (or its first piece "3.1.4~1")
  Clause 4.2 (12) / Clause 3.1.1(vii)               -> the piece of that clause that holds item (12) / (vii)
  Definition 2.1.15                                 -> the definition chunk
  Section 4.14 / Section 1 / Section (1) / Section No. 4 / Sections 4.6 and 4.7
  benefit B7, section B1 (Tata benefit codes)       -> "2.B7"
  Annexure II / Annexure A                          -> "Annexure II" (or its first piece)
  Excl05 / Code- Excl 05 in another chunk's text    -> the policy's ExclNN chunk
Section references to a definitions section ("general definitions (Section 1)") also get a second, heuristic edge to
the definition whose title the anchor names (method title_match), because the section chunk itself is only an intro.
References to laws ("Section 56(1) of the said Act") are marked external and are not counted as unresolved.

Run:  .venv/bin/python scripts/index/xref_graph.py
Writes data/parsed/xref_edges.csv and data/parsed/xref_report.md
"""
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CHUNKS = ROOT / "data" / "parsed" / "chunks"
OUT_CSV = ROOT / "data" / "parsed" / "xref_edges.csv"
OUT_MD = ROOT / "data" / "parsed" / "xref_report.md"
POLICIES = ["tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire"]

NUM = r"\d+(?:\.\d+)*"
CLAUSE = re.compile(rf"\bClauses?\s+(?:No\.?\s*)?\(?({NUM})\)?((?:\s*(?:,|and|&|or)\s*{NUM})*)", re.I)
SECTION = re.compile(rf"\bSections?\s+(?:No\.?\s*)?\(?({NUM}|[A-Z]\d{{1,2}})\)?((?:\s*(?:,|and|&|or)\s*{NUM})*)", re.I)
DEFINITION = re.compile(rf"\bDefinitions?\s+(?:No\.?\s*)?({NUM})", re.I)  # Care: "(as explained in Definition 2.1.15)"
SUBITEM = re.compile(r"^\s*\(([ivxl]{1,5}|\d{1,2}|[a-z])\)")  # "Clause 4.2 (12)", "Clause 3.1.1(vii) (a)"
BENEFIT = re.compile(r"\b(?:benefits?|sections?)\s+(B\d{1,2})\b", re.I)
ANNEXURE = re.compile(r"\bAnnexure\s*[-–]?\s*([IVX]+|[A-E])\b")
ANNEXURE_OCR = re.compile(r"\bAnnexure\s*\|\s*[-–]?\s*List\b")  # Tata's scan reads "Annexure I - List I" as "Annexure | - List |"
LIST_REF = re.compile(r"\bLists?\s+([IVX]+(?:\s*(?:,|&|and|to|–|-)\s*[IVX]+)*)\s+of\s*$")  # "List I,II,III,IV of Annexure I"
ROMAN_ORDER = ["I", "II", "III", "IV", "V"]
NOT_IN_CORPUS = "external_not_in_corpus"
EXCL = re.compile(r"\bExcl\s?(\d{1,2})\b(?![.\d])")  # "Excl05"; not "Excl 5.2.3", that is clause 5.2.3
EXCL_CLAUSE = re.compile(rf"\bExcl\s?({NUM})(?<=\d)(?=\W|$)")  # Aspire: "(Excl 5.2.3 will not apply ...)"
EXTERNAL = re.compile(r"^[^;.]{0,45}?\b(?:Act|Rules|Regulations|Code of)\b", re.I)  # "of the said act", "Insurance Act"
WEBSITE = re.compile(r"website[^.]{0,40}$", re.I)  # "uploaded on Our website under Annexure B": a document outside the wording


def load(policy):
    with open(CHUNKS / f"{policy}.jsonl") as f:
        return [json.loads(line) for line in f]


def short(chunk_id):
    return chunk_id.split(":", 2)[2]


def root(sid):
    return sid.split("~")[0]


class Index:
    """Resolves a textual target to chunk ids of ONE policy."""

    def __init__(self, chunks):
        self.chunks = {short(c["chunk_id"]): c for c in chunks}
        self.by_root = defaultdict(list)
        for sid in self.chunks:
            self.by_root[root(sid)].append(sid)
        for k in self.by_root:
            self.by_root[k].sort(key=lambda s: (int(s.split("~")[1]) if "~" in s else 0, s))

    def first(self, key):
        """(chunk id, n pieces) for a clause id such as '3.1.4': the clause itself or its first piece."""
        ids = self.by_root.get(key)
        return (ids[0], len(ids)) if ids else (None, 0)

    def piece_with_item(self, key, label):
        """For 'Clause 4.2 (12)': the piece of clause 4.2 that holds item (12). Tried in this order, first piece wins:
        (1) a line that starts with '(12)' / '12.' / '12)';  (2) a heading-like '(12) Capital' inside a line that is
        not itself a pointer ('clause no.3.1.1 (vii) holds good'). None when no piece matches."""
        ids = self.by_root.get(key, [])
        lab = re.escape(label)
        line_start = re.compile(rf"^\s*\(?{lab}[.)]", re.M)
        heading = re.compile(rf"(?<!clause no\.\d)(?<!no\.)(?<![\w.])\({lab}\)\s+[A-Z]")
        for pat in (line_start, heading):
            for sid in ids:
                t = " ".join(self.chunks[sid]["text"].split()) if pat is heading else self.chunks[sid]["text"]
                hits = [m for m in pat.finditer(t) if not re.search(r"(?:clause|no\.?)\s*[\d.]*\s*$", t[max(0, m.start() - 25):m.start()], re.I)]
                if hits:
                    return sid
        return None

    def excl(self, num):
        key = f"Excl{int(num):02d}"
        for sid in sorted(self.chunks):
            if root(sid).endswith("." + key):
                return self.first(root(sid))
        return None, 0

    def annexure(self, label):
        for key in (f"Annexure {label}", f"Annexure {label}.1"):
            if key in self.by_root:
                return self.first(key)
        return None, 0

    def list_pieces(self, label, lists):
        """Pieces of Annexure <label> that carry a heading 'List II' ... for the named lists (a list can run over several pieces)."""
        out = []
        for sid in self.by_root.get(f"Annexure {label}", []):
            heads = set(re.findall(r"^\s*List\s+([IVX]+)\b", self.chunks[sid]["text"], re.M))
            if heads & lists:
                out.append(sid)
        return out

    def definitions_in(self, section_id):
        return [sid for sid in self.chunks if sid.startswith(section_id + ".") and not sid.startswith(section_id + ".Excl")
                and "Definition" in self.chunks[section_id]["title"]] if section_id in self.chunks else []


def split_numbers(first, tail):
    return [first] + re.findall(NUM, tail or "")


GENERIC = {"treatment", "treatments", "hospitalization", "hospitalisation", "expenses", "insurance", "insured"}


def distinctive_words(title):
    """Words of 10+ letters that are not generic insurance words ('domiciliary' yes, 'treatment' no)."""
    return {w for w in re.findall(r"[a-z]{10,}", title.lower()) if w not in GENERIC}


PAREN_TERM = re.compile(r"^\s*\(([A-Z][A-Za-z/&\- ]{3,50})\)")
FOR_TERM = re.compile(r"^\s*(?:for|on|about)\s+([A-Z][A-Za-z/&\-]*(?:\s+[A-Za-z/&\-]+){0,6}?)(?=\s+(?:will|shall|is|are|would)\b|[.,;(]|$)")


def named_term(after):
    """The name a reference gives its target: 'Section 4.1 (Inpatient Care)' or 'Clause 2.1.37 for Reasonable and Customary Charges'."""
    m = PAREN_TERM.match(after) or FOR_TERM.match(after)
    return m.group(1).strip().lower() if m else None


def check_name(idx, dst, after):
    """Returns (dst, note, method). If the reference names its target and the target's title does not carry that name,
    re-route to the ONE chunk of the same section whose title does (the document's own numbers can be stale)."""
    term = named_term(after)
    if not dst or not term:
        return dst, "", "pattern"
    def norm(x):  # "in-patient care" == "Inpatient Care", "post- hospitalization" == "Post-hospitalization"
        return re.sub(r"[^a-z0-9]", "", x.lower())
    title = idx.chunks[dst]["title"]
    if norm(term) in norm(title) or norm(title) in norm(term):
        return dst, "", "pattern"
    family = ".".join(root(dst).split(".")[:2]) + "."
    hits = sorted({root(sid) for sid, c in idx.chunks.items() if sid.startswith(family) and norm(term) in norm(c["title"])})
    if len(hits) == 1:
        new, _ = idx.first(hits[0])
        return new, f"document number points at '{idx.chunks[dst]['title'][:40]}'; re-routed by name '{term}'", "title_corrected"
    return dst, f"name mismatch: reference says '{term}', target is '{idx.chunks[dst]['title'][:40]}'", "pattern"


def find_refs(src_sid, chunk, idx):
    text = re.sub(r"\s+", " ", chunk["text"])
    own_code = re.search(r"Excl(\d{1,2})", src_sid)
    edges = []

    def add(dst, matched, ref_type, method="pattern", n_pieces=1, note=""):
        if dst and root(dst) == root(src_sid):
            return  # a chunk pointing at itself (or at another piece of itself) is not a cross-reference
        if not dst and not note:
            key = matched.split(" ", 1)[-1]
            note = ("the section exists but has no chunk of its own (its text is in child chunks)"
                    if any(sid.startswith(key + ".") for sid in idx.chunks) else "no chunk with that id in this policy")
        edges.append({"src_chunk": chunk["chunk_id"], "dst_chunk": f"{chunk['policy_id']}:wording:{dst}" if dst else "",
                      "matched_text": matched, "resolved": "yes" if dst else "no", "ref_type": ref_type,
                      "method": method, "note": (note + (f" target has {n_pieces} pieces, first one linked" if n_pieces > 1 else "")).strip()})

    for m in CLAUSE.finditer(text):
        if EXTERNAL.match(text[m.end():m.end() + 60]):
            add(None, m.group(0), "clause", note="external law"); edges[-1]["resolved"] = "external"
            continue
        sub = SUBITEM.match(text[m.end():])
        for num in split_numbers(m.group(1), m.group(2)):
            dst, n = idx.first(num)
            note = ""
            if sub and n > 1 and num == m.group(1) and not m.group(2):
                better = idx.piece_with_item(num, sub.group(1))
                if better and better != dst:
                    dst, note = better, f"piece holding item ({sub.group(1)})"
            method = "pattern"
            if not sub and num == m.group(1) and not m.group(2):
                dst, nm_note, method = check_name(idx, dst, text[m.end():m.end() + 80])
                note = note or nm_note
            add(dst, f"Clause {num}" + (f" ({sub.group(1)})" if sub and num == m.group(1) else ""), "clause", method=method, n_pieces=n if not note else 1, note=note)
    for m in SECTION.finditer(text):
        label = m.group(1)
        if re.fullmatch(r"B\d{1,2}", label, re.I):
            continue  # "section B1" is handled by BENEFIT
        if EXTERNAL.match(text[m.end():m.end() + 60]):
            add(None, m.group(0), "section", note="external law"); edges[-1]["resolved"] = "external"
            continue
        for num in split_numbers(label, m.group(2)):
            dst, n = idx.first(num)
            method, nm_note = "pattern", ""
            if num == label and not m.group(2):
                dst, nm_note, method = check_name(idx, dst, text[m.end():m.end() + 80])
            add(dst, f"Section {num}", "section", method=method, n_pieces=n, note=nm_note)
            if dst and re.fullmatch(r"\d+", num):  # whole definitions section: also link the definition the anchor names
                title_words = distinctive_words(chunk["title"])
                scored = []
                for d in idx.definitions_in(num):
                    t = idx.chunks[d]["title"].lower()
                    phrase = len(t.split()) >= 2 and t in text.lower()
                    shared = title_words & distinctive_words(t)
                    if phrase or shared:
                        scored.append((phrase, len(t), d))
                for _, _, d in sorted(scored, reverse=True)[:2]:
                    add(d, f"Section {num} -> definition '{idx.chunks[d]['title']}'", "section_definition", method="title_match")
    for m in DEFINITION.finditer(text):
        dst, n = idx.first(m.group(1))
        dst, nm_note, method = check_name(idx, dst, text[m.end():m.end() + 80])
        add(dst, f"Definition {m.group(1)}", "definition", method=method, n_pieces=n, note=nm_note)
    for m in BENEFIT.finditer(text):
        dst, n = idx.first(f"2.{m.group(1).upper()}")
        add(dst, f"benefit {m.group(1).upper()}", "benefit", n_pieces=n)
    def annexure_edge(label, start):
        """Link an annexure reference to the piece(s) that hold it; no such chunk -> status external_not_in_corpus."""
        before = text[max(0, start - 60):start]
        if WEBSITE.search(before) or not idx.by_root.get(f"Annexure {label}"):
            add(None, f"Annexure {label}", "annexure", note="annexure is on the insurer's website / not in the wording chunks")
            edges[-1]["resolved"] = NOT_IN_CORPUS
            return
        lm = LIST_REF.search(before)
        if lm:
            toks = re.findall(r"[IVX]+", lm.group(1))
            wanted = set(toks)
            if re.search(r"to|–|-", lm.group(1)) and len(toks) == 2 and all(t in ROMAN_ORDER for t in toks):
                a, b = ROMAN_ORDER.index(toks[0]), ROMAN_ORDER.index(toks[1])
                wanted = set(ROMAN_ORDER[a:b + 1])
            pieces = idx.list_pieces(label, wanted)
            if pieces:
                for sid in pieces:
                    add(sid, f"Annexure {label} List {','.join(sorted(wanted, key=ROMAN_ORDER.index))}", "annexure", method="list_piece",
                        note="piece holds a named list")
                return
        dst, n = idx.annexure(label)
        add(dst, f"Annexure {label}", "annexure", n_pieces=n)

    for m in ANNEXURE.finditer(text):
        if re.match(r"Annexure", src_sid) and m.group(1) in src_sid:
            continue
        annexure_edge(m.group(1), m.start())
    for m in ANNEXURE_OCR.finditer(text):
        annexure_edge("I", m.start())
    for m in EXCL_CLAUSE.finditer(text):
        if "." in m.group(1):
            dst, n = idx.first(m.group(1).rstrip("."))
            add(dst, f"Excl {m.group(1)}", "clause", n_pieces=n)
    for m in EXCL.finditer(text):
        if own_code and int(m.group(1)) == int(own_code.group(1)):
            continue
        dst, n = idx.excl(m.group(1))
        add(dst, f"Excl{int(m.group(1)):02d}", "excl_code", n_pieces=n)
    return edges


def main():
    all_edges = []
    for policy in POLICIES:
        chunks = load(policy)
        idx = Index(chunks)
        for c in chunks:
            all_edges.extend(find_refs(short(c["chunk_id"]), c, idx))
    seen, edges = set(), []
    for e in all_edges:
        key = (e["src_chunk"], e["dst_chunk"], e["matched_text"])
        if key not in seen:
            seen.add(key)
            edges.append(e)
    # a piece pointing at a clause counts once per (src root, dst); keep all rows, the report counts them as written
    fields = ["src_chunk", "dst_chunk", "matched_text", "resolved", "ref_type", "method", "note"]
    with open(OUT_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(edges)

    by_pol = defaultdict(list)
    for e in edges:
        by_pol[e["src_chunk"].split(":")[0]].append(e)
    lines = ["# Cross-reference graph report (B1)", "",
             "Generated by `scripts/index/xref_graph.py`; edges in `data/parsed/xref_edges.csv`. External laws are not counted as unresolved.", "",
             "| policy | edges | resolved | unresolved | external law/site | not in corpus (annexure) | unresolved rate (of non-external) | source chunks with a resolved edge |",
             "|---|---|---|---|---|---|---|---|"]
    tot = Counter()
    for p in POLICIES:
        es = by_pol[p]
        c = Counter(e["resolved"] for e in es)
        srcs = {e["src_chunk"] for e in es if e["resolved"] == "yes"}
        non_ext = c["yes"] + c["no"]
        lines.append(f"| {p} | {len(es)} | {c['yes']} | {c['no']} | {c['external']} | {c[NOT_IN_CORPUS]} | "
                     f"{(c['no'] / non_ext * 100 if non_ext else 0):.0f}% | {len(srcs)} |")
        tot.update(c)
    non_ext = tot["yes"] + tot["no"]
    lines += ["", f"All policies: {sum(tot.values())} edges, {tot['yes']} resolved, {tot['no']} unresolved, {tot['external']} external law/site, {tot[NOT_IN_CORPUS]} annexure not in corpus; "
                  f"unresolved rate {tot['no'] / non_ext * 100:.0f}% of the {non_ext} internal references.", "",
              "By type: " + ", ".join(f"{k} {v}" for k, v in Counter(e["ref_type"] for e in edges).most_common()), ""]
    lines += ["## Annexure edges per policy", "", "| policy | annexure edges | to a chunk | external_not_in_corpus | unresolved |", "|---|---|---|---|---|"]
    for p in POLICIES:
        an = [e for e in by_pol[p] if e["ref_type"] == "annexure"]
        c = Counter(e["resolved"] for e in an)
        lines.append(f"| {p} | {len(an)} | {c['yes']} | {c[NOT_IN_CORPUS]} | {c['no']} |")
    lines += [""]
    lines += ["## Unresolved (all of them)", "", "| source | matched text | why it is probably unresolved |", "|---|---|---|"]
    for e in edges:
        if e["resolved"] == "no":
            lines.append(f"| `{e['src_chunk']}` | {e['matched_text']} | {e['note']} |")
    fixed = [e for e in edges if e["method"] == "title_corrected"]
    mism = [e for e in edges if e["note"].startswith("name mismatch")]
    lines += ["", f"## Stale numbers in the documents ({len(fixed)} re-routed by name, {len(mism)} name mismatches left as they are)", "",
              "| source | matched | linked to | note |", "|---|---|---|---|"]
    for e in fixed + mism:
        lines.append(f"| `{e['src_chunk']}` | {e['matched_text']} | `{e['dst_chunk']}` | {e['note']} |")
    lines += ["", "## Examples of resolved edges (first of each type per policy)", "", "| source | matched | target | type / method |", "|---|---|---|---|"]
    shown = set()
    for e in edges:
        k = (e["src_chunk"].split(":")[0], e["ref_type"])
        if e["resolved"] == "yes" and k not in shown:
            shown.add(k)
            lines.append(f"| `{e['src_chunk']}` | {e['matched_text']} | `{e['dst_chunk']}` | {e['ref_type']} / {e['method']} |")
    known = [("care_classic:wording:3.2.6", "care_classic:wording:3.1.4~1", "Care International Second Opinion -> Clause 3.1.4"),
             ("tata_medicare_plus:wording:2.B6", "tata_medicare_plus:wording:1.i.14", "Tata domiciliary -> general definitions (Section 1), the definition Domiciliary Hospitalization"),
             ("tata_medicare_plus:wording:2.B6", "tata_medicare_plus:wording:1", "Tata domiciliary -> Section 1 (definitions intro chunk)")]
    lines += ["", "## Known cases", "", "| case | edge present |", "|---|---|"]
    keys = {(e["src_chunk"], e["dst_chunk"]) for e in edges if e["resolved"] == "yes"}
    for s, d, label in known:
        lines.append(f"| {label} | {'yes' if (s, d) in keys else '**NO**'} |")
    OUT_MD.write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:16]))
    print("known cases:", [(label[:30], (s, d) in keys) for s, d, label in known])


if __name__ == "__main__":
    main()
