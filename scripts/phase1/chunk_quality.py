#!/usr/bin/env python3
"""Phase 1, step 6: chunk-quality analysis -- garble detection, automatic
extractor selection (decision recorded in docs/parse_comparison.md), the
exclusion-code standard-title table, and chunk_id disambiguation.

Garble score: share of "fragment" tokens in a chunk's body text, where a
fragment is a token of 1-2 alphabetic characters that is NOT a recognised
list-marker ("a.", "ii", "1.") or common short English word ("is", "of",
"to"...). A bare 1-2-character-token share would flag nearly every chunk,
since numbered lists and short words are normal in policy wording -- the
exclusion list is what turns this into a real signal instead of noise.

Standard exclusion-code title table: IRDAI's ExclNN codes name the same
exclusion for every insurer by regulation, so Care Classic's and Niva
ReAssure's titles for a given code should agree -- and did, for every code
both documents extracted cleanly (checked below, not assumed). That
agreement is the evidence used to fill in a clean title for a code where a
document's own extraction only produced a fragment or a bare-code fallback
(Tata, and a few spots in Aspire).

Run from the project folder:  python scripts/phase1/chunk_quality.py
"""
import json
import re
from pathlib import Path

from chunk_config import CONFIG, EXCL_TITLE_ALIASES, EXCL_TABLE_SOURCES, EXCL_MIN_AGREE, EXCL_CONFIRMED_TITLES
from chunk_section_tree import build_policy_tree

ROOT = Path(__file__).resolve().parent.parent.parent

FRAGMENT_EXCLUDE = {
    "a", "an", "i", "is", "in", "on", "at", "to", "of", "or", "if", "as", "by",
    "we", "he", "be", "it", "no", "so", "up", "us", "my", "do", "ok",
    "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x",
}
GARBLE_THRESHOLD = 0.10


def is_fragment(token):
    bare = re.sub(r"[^A-Za-z]", "", token)
    if len(bare) not in (1, 2):
        return False
    if bare.lower() in FRAGMENT_EXCLUDE:
        return False
    if re.fullmatch(r"[a-zA-Z]\.", token):  # "a." "b." list markers -- period required
        return False
    return True


def garble_score(text):
    tokens = text.split()
    if not tokens:
        return 0.0
    frags = sum(1 for t in tokens if is_fragment(t))
    return frags / len(tokens)


def walk_all(top_walk, tree):
    out = []
    def rec(children):
        for n in children:
            out.append(n)
            rec(n["children"])
    for sec in top_walk:
        out.append(sec)
        rec(tree[sec["number"]])
    return out


SINGLE_LETTER_RE = re.compile(r"^[A-Za-z][.,]?$")


def collapse_single_letter_runs(text, min_run=3):
    """Joins runs of 3+ CONSECUTIVE single-letter tokens ("v i o l e n t" ->
    "violent"). Safe specifically because every token in the run is exactly one
    character -- there's no word-boundary ambiguity the way there is when
    fragments of different lengths (2-3 chars) are mixed in (Tata's garbling
    mixes single letters with 2-3 letter fragments like "fo", "ll", "ex", "pe"
    -- this narrow repair leaves those runs alone rather than guessing wrong).
    This is the only repair promoted to text_repaired (i.e. claimed as fixed),
    and only for Care Classic."""
    tokens = text.split()
    out, i = [], 0
    while i < len(tokens):
        if SINGLE_LETTER_RE.match(tokens[i]):
            j = i
            while j < len(tokens) and SINGLE_LETTER_RE.match(tokens[j]):
                j += 1
            if j - i >= min_run:
                out.append("".join(t.rstrip(".,") for t in tokens[i:j]))
                i = j
                continue
        out.append(tokens[i])
        i += 1
    return " ".join(out)


def single_letter_runs(tokens, min_run=3):
    """(start, end) token spans of runs of >= min_run consecutive single-letter tokens."""
    spans, i = [], 0
    while i < len(tokens):
        if SINGLE_LETTER_RE.match(tokens[i]):
            j = i
            while j < len(tokens) and SINGLE_LETTER_RE.match(tokens[j]):
                j += 1
            if j - i >= min_run:
                spans.append((i, j))
            i = max(j, i + 1)
        else:
            i += 1
    return spans


def build_vocab(texts, min_run=3):
    """Lower-case letters-only words that occur as ordinary words in `texts`, with every
    single-letter run removed first so a garbled word cannot vouch for itself."""
    vocab = set()
    for text in texts:
        tokens = text.split()
        skip = set()
        for i, j in single_letter_runs(tokens, min_run):
            skip.update(range(i, j))
        for k, t in enumerate(tokens):
            if k not in skip:
                w = re.sub(r"[^a-z]", "", t.lower())
                if len(w) >= 2:
                    vocab.add(w)
    return vocab


def collapse_verified_runs(text, vocab, min_run=3):
    """Like collapse_single_letter_runs, but a run is joined only if the joined letters form
    a word that already occurs elsewhere in the corpus (vocab). Care's letter-spaced text
    also lost the spaces BETWEEN words ("i n s u r a n c e c o m p a n y"), so a blind join
    glues words together ("insurancecompany"). An unverified run is left exactly as
    extracted and the piece stays flagged as suspect."""
    tokens = text.split()
    spans = {i: j for i, j in single_letter_runs(tokens, min_run)}
    out, i = [], 0
    while i < len(tokens):
        if i in spans:
            j = spans[i]
            joined = "".join(t.rstrip(".,") for t in tokens[i:j])
            if re.sub(r"[^a-z]", "", joined.lower()) in vocab:
                out.append(joined)
            else:
                out.extend(tokens[i:j])
            i = j
            continue
        out.append(tokens[i])
        i += 1
    return " ".join(out)


def build_word_counts(texts, min_run=3):
    """Like build_vocab but returns a Counter of lower-case letters-only words (length >= 2),
    with single-letter runs removed first. Used as the frequency table for segmentation."""
    from collections import Counter
    counts = Counter()
    for text in texts:
        tokens = text.split()
        skip = set()
        for i, j in single_letter_runs(tokens, min_run):
            skip.update(range(i, j))
        for k, t in enumerate(tokens):
            if k not in skip:
                w = re.sub(r"[^a-z]", "", t.lower())
                if len(w) >= 2:
                    counts[w] += 1
    return counts


DICT_PATH = "/usr/share/dict/words"


def load_dictionary(path=DICT_PATH):
    """(set of lower-case words, sha256 prefix) or (empty set, None) if the file is absent.
    Only used to vouch for a word the corpus has never shown; recorded in _build_info.json."""
    import hashlib
    try:
        raw = open(path, "rb").read()
    except OSError:
        return set(), None
    words = {w.strip().lower() for w in raw.decode("utf-8", "ignore").splitlines()}
    return {w for w in words if w.isalpha() and (len(w) >= 2 or w in ("a", "i"))}, hashlib.sha256(raw).hexdigest()[:16]


SHORT_WORDS = {"of", "to", "in", "on", "at", "by", "or", "as", "is", "it", "be", "an", "if", "so",
               "no", "do", "we", "up", "us", "he", "me", "my", "am"}


def _word_cost(w, counts, dictionary, total):
    """Cost of w as one word in a segmentation, or None if w is not acceptable. The corpus
    contains garbled fragments ("ti", "ting", "nuous"), so a corpus count alone is not enough:
    'a' is allowed; two-letter words only from SHORT_WORDS; 3-4 letter words must also be real
    dictionary words (when a dictionary exists); longer corpus words need a count of at least 3."""
    import math
    if w == "a":
        return -math.log(0.02)
    if len(w) == 1:
        return None
    if len(w) == 2:
        return -math.log(max(counts.get(w, 0), 1) / total) if w in SHORT_WORDS else None
    c = counts.get(w, 0)
    if c:
        if len(w) <= 4 and dictionary and w not in dictionary:
            return None
        if len(w) <= 4 and not dictionary and c < 5:
            return None
        if len(w) >= 5 and c < 3 and w not in dictionary:
            return None
        return -math.log(c / total)
    if w in dictionary and len(w) >= 4:  # >= 4: short dictionary entries ("ing", "ter") are fragments
        return -math.log(0.5 / total) + 2.0
    return None


def segment_letters(letters, counts, dictionary, max_word=24):
    """Best split of a letters-only string into acceptable words (see _word_cost), or None. A
    string with an unknown piece (e.g. a word cut off at the edge of a run) is refused, not guessed."""
    total = sum(counts.values()) or 1
    n = len(letters)
    INF = float("inf")
    best = [INF] * (n + 1)
    back = [0] * (n + 1)
    best[0] = 0.0
    for i in range(1, n + 1):
        for j in range(max(0, i - max_word), i):
            if best[j] == INF:
                continue
            cost = _word_cost(letters[j:i], counts, dictionary, total)
            if cost is not None and best[j] + cost < best[i]:
                best[i], back[i] = best[j] + cost, j
    if best[n] == INF:
        return None
    out, i = [], n
    while i > 0:
        out.append(letters[back[i]:i])
        i = back[i]
    return out[::-1]


def segment_unverified_runs(text, counts, dictionary, min_run=3):
    """For SEARCH text only. A single-letter run that is a known word is joined; otherwise it is
    segmented into words if every piece is known; otherwise it is left as extracted. Segmented
    words come out lower-case."""
    vocab = set(counts)
    tokens = text.split()
    spans = {i: j for i, j in single_letter_runs(tokens, min_run)}
    out, i = [], 0
    while i < len(tokens):
        if i in spans:
            j = spans[i]
            letters = re.sub(r"[^a-z]", "", "".join(tokens[i:j]).lower())
            if letters in vocab:
                out.append("".join(t.rstrip(".,") for t in tokens[i:j]))
            else:
                seg = segment_letters(letters, counts, dictionary)
                out.extend(seg if seg else tokens[i:j])
            i = j
            continue
        out.append(tokens[i])
        i += 1
    return " ".join(out)


INFLECTION_SUFFIXES = ("s", "es", "ed", "d", "ing", "ly", "ally", "er", "ers", "ings", "ness", "ment",
                       "ments", "ation", "ations", "ion", "ions", "ised", "ized", "ising", "izing",
                       "isation", "ically", "ical", "al", "ble", "ity")
GLUE_TOKEN_RE = re.compile(r"^([^A-Za-z]*)([a-z]{5,})([^A-Za-z]*)$")


def is_inflection(word, counts, dictionary):
    """True if word is a dictionary/corpus word plus a common suffix. The dictionary
    (Webster's Second, 1934) has few inflected forms, so 'customers' or 'managing' would
    otherwise look unknown and be split."""
    for suf in INFLECTION_SUFFIXES:
        if word.endswith(suf) and len(word) - len(suf) >= 4:
            base = word[:-len(suf)]
            doubled = base[:-1] if len(base) > 1 and base[-1] == base[-2] else base
            for cand in (base, base + "e", doubled):
                if cand in dictionary or counts.get(cand, 0) >= 3:
                    return True
    return False


def _glue_piece_ok(piece, is_last, counts, dictionary):
    if piece == "a":
        return not is_last  # 'a' as the final piece is almost always a cut-off word ("medica" -> "medic a")
    if piece in SHORT_WORDS:
        return True
    if len(piece) <= 3:
        return counts.get(piece, 0) >= 20
    # the dictionary holds obscure fragments ("ioni", "zati"), so a short piece must also be seen in
    # the corpus; only a longer piece may rely on the dictionary alone
    if len(piece) <= 5:
        return counts.get(piece, 0) >= 3 or is_inflection(piece, counts, dictionary)
    return piece in dictionary or counts.get(piece, 0) >= 3 or is_inflection(piece, counts, dictionary)


def segment_glued_tokens(text, counts, dictionary):
    """SEARCH text only. A lower-case token that is not a known word, not an inflection of one, and
    splits cleanly into known words ("consultationor" -> "consultation or") keeps its original form
    and gets the pieces appended after it, so a wrong split can only add noise, never remove a real
    word. Needs a dictionary; without one nothing is split. Returns (text, tokens_touched)."""
    if not dictionary:
        return text, 0
    out, touched = [], 0
    for t in text.split():
        out.append(t)
        m = GLUE_TOKEN_RE.match(t)
        if not m:
            continue
        w = m.group(2)
        if w in dictionary or counts.get(w, 0) >= 3 or is_inflection(w, counts, dictionary):
            continue
        seg = segment_letters(w, counts, dictionary)
        if seg and len(seg) >= 2 and all(_glue_piece_ok(p, k == len(seg) - 1, counts, dictionary)
                                         for k, p in enumerate(seg)):
            out.extend(seg)
            touched += 1
    return " ".join(out), touched


def collapse_fragment_runs(text, min_run=3):
    """Joins runs of 3+ CONSECUTIVE 1-2 character fragment tokens. Broader (and
    less safe) than collapse_single_letter_runs -- mixed fragment lengths lose
    the original word boundaries ("fo r" + "ex pe nse s fo r" -> "forexpe
    nse sfor", not "for expenses for"). NOT promoted to text_repaired or used
    to decide text_quality for that reason; only ever used for search_text,
    where an imperfectly-merged token is still more useful for keyword/fuzzy
    matching than the raw fragments, and nothing claims it's the correct text."""
    tokens = text.split()
    out, i = [], 0
    while i < len(tokens):
        if is_fragment(tokens[i]):
            j = i
            while j < len(tokens) and is_fragment(tokens[j]):
                j += 1
            if j - i >= min_run:
                out.append("".join(tokens[i:j]))
                i = j
                continue
        out.append(tokens[i])
        i += 1
    return " ".join(out)


def tag_garble(nodes, repair=False):
    """Mutates each node in place. Always sets text_raw. When repair=True
    (Care Classic only -- see collapse_single_letter_runs), also sets
    text_repaired and recomputes the garble score against it; text_quality is
    'suspect' only if the score is still above threshold after repair.
    Without repair (everyone else), text_quality is 'suspect' purely off the
    raw score, and search_text carries the same repair applied for free-text
    search robustness WITHOUT claiming the chunk is fixed (Tata keeps
    text_quality: suspect regardless, since its garbling mixes fragment
    lengths that this narrow repair can't safely resolve)."""
    flagged = []
    for n in nodes:
        text = " ".join(n.get("body_lines", []))
        if not text.strip():
            continue
        n["text_raw"] = text
        score = garble_score(text)
        n["search_text"] = collapse_fragment_runs(text)
        if repair:
            repaired = collapse_single_letter_runs(text)
            repaired_score = garble_score(repaired)
            n["text_repaired"] = repaired
            final_score = repaired_score
        else:
            final_score = score
        if final_score >= GARBLE_THRESHOLD:
            n["text_quality"] = "suspect"
            n["garble_score"] = round(final_score, 3)
            flagged.append(n)
    return flagged


def is_bad_title(title):
    """A title is bad if it's the bare fallback placeholder itself, a sentence
    continuation (starts lowercase), or too short to be a real phrase (<4
    chars). NOT "< 15 chars" -- that was the original check, and it wrongly
    rejected genuinely clean, legitimately short titles like Care's "Breach
    of law" (13 chars) for Excl10, which is exactly how Excl10 silently fell
    out of the cross-verified table in the previous round."""
    if re.fullmatch(r"Excl\d+", title):
        return True
    return len(title) < 4 or title[:1].islower()


def _title_key(title):
    """Letters-only, first 12 characters, after the written alias list is applied."""
    title = EXCL_TITLE_ALIASES.get(title, title)
    return re.sub(r"[^a-z]", "", title.lower())[:12]


def build_standard_excl_table():
    """Cross-checks exclusion-code titles across EXCL_TABLE_SOURCES (Care, ReAssure, Aspire).
    A code enters the table only if at least EXCL_MIN_AGREE sources agree on its title (after the
    written aliases in chunk_config). Returns (table, disagreements, dissent):
      table          {code: title}
      disagreements  [(code, {pid: title})] codes with >= 2 clean titles but no agreeing pair
      dissent        [(code, pid, title)] a source that was outvoted by an agreeing pair
    Codes with fewer than 2 clean titles anywhere are simply absent (no cross-check possible)."""
    titles_by_code = {}
    for pid in EXCL_TABLE_SOURCES:
        pt = build_policy_tree(pid, CONFIG[pid])
        for n in walk_all(pt.top_walk, pt.tree):
            m = re.match(r"^\d+\.Excl(\d+)$", n.get("id", ""))
            if m and not is_bad_title(n["title"]):
                titles_by_code.setdefault(m.group(1), {})[pid] = n["title"]

    table, disagreements, dissent = {}, [], []
    for code in sorted(titles_by_code):
        by_pid = titles_by_code[code]
        if len(by_pid) < EXCL_MIN_AGREE:
            continue  # not enough sources to cross-verify
        groups = {}
        for pid in EXCL_TABLE_SOURCES:  # priority order keeps the result deterministic
            if pid in by_pid:
                groups.setdefault(_title_key(by_pid[pid]), []).append(pid)
        best = max(groups.values(), key=lambda g: (len(g), -EXCL_TABLE_SOURCES.index(g[0])))
        if len(best) >= EXCL_MIN_AGREE:
            table[code] = EXCL_TITLE_ALIASES.get(by_pid[best[0]], by_pid[best[0]])
            for pid in by_pid:
                if pid not in best:
                    dissent.append((code, pid, by_pid[pid]))
        else:
            disagreements.append((code, by_pid))
    for code, (title, _evidence) in EXCL_CONFIRMED_TITLES.items():  # owner-confirmed, never overrides a vote
        table.setdefault(code, title)
    return table, disagreements, dissent


def apply_standard_table(nodes, table, override_mismatch=False):
    """Fill a bare-code title from the cross-verified table. override_mismatch (OCR documents): also
    replace a title that does not match the table's, since an OCR title can be garbled ("(c)30DaysWaiting
    Period"); the original heading line then stays in the chunk text (heading_in_body)."""
    applied = []
    for n in nodes:
        m = re.match(r"^\d+\.Excl(\d+)$", n.get("id", ""))
        if (m and override_mismatch and n.get("title_quality") != "fallback" and m.group(1) in table
                and n.get("heading_line")
                and re.sub(r"[^a-z]", "", n["title"].lower())[:12] != re.sub(r"[^a-z]", "", table[m.group(1)].lower())[:12]):
            n["heading_in_body"] = True
            n["title"], n["title_quality"], n["title_source"] = table[m.group(1)], "ok", "standard_table"
            applied.append(n)
            continue
        if m and n.get("title_quality") == "fallback" and m.group(1) in table:
            n["title"] = table[m.group(1)]
            n["title_quality"] = "ok"
            n["title_source"] = "standard_table"
            applied.append(n)
    return applied


def assign_chunk_ids(pid, top_walk, tree):
    """clause_id alone (e.g. "3.1") is NOT always unique within a policy --
    Tata restarts flat numbering in more than one top-level section with no
    group marker to scope it. Checked directly rather than assumed: count
    occurrences of each base clause_id; anything occurring once keeps a plain
    id, anything occurring more than once gets an ordinal suffix "#N" (by
    order of appearance) on every occurrence -- not a page number, since a
    page number is a property of the extraction, not the clause, and the
    ordinal is what stays stable if the extractor ever changes."""
    nodes = walk_all(top_walk, tree)
    base_ids = [n.get("number") and str(n["number"]) or n["id"] for n in nodes]
    counts = {}
    for bid in base_ids:
        counts[bid] = counts.get(bid, 0) + 1

    seen = {}
    chunk_ids = []
    for n, bid in zip(nodes, base_ids):
        if counts[bid] > 1:
            seen[bid] = seen.get(bid, 0) + 1
            suffix = f"#{seen[bid]}"
        else:
            suffix = ""
        chunk_id = f"{pid}:wording:{bid}{suffix}"
        n["chunk_id"] = chunk_id
        chunk_ids.append(chunk_id)
    return chunk_ids


def print_compact_tree(pid, top_walk, tree):
    def count_leaves(children):
        return sum(1 + count_leaves(n["children"]) for n in children)

    print(f"{pid}:")
    for sec in top_walk:
        n_clauses = count_leaves(tree[sec["number"]])
        print(f"  {sec['number']}. {sec['title']}  (p{sec['page']}, {n_clauses} clauses)")


def main():
    table, disagreements, dissent = build_standard_excl_table()
    print(f"Standard exclusion-code title table: {len(table)} codes with >= {EXCL_MIN_AGREE} of "
          f"{len(EXCL_TABLE_SOURCES)} sources agreeing")
    for code, pid, title in dissent:
        print(f"  outvoted: Excl{code} {pid} says {title!r}")
    if disagreements:
        print("Disagreements (not added to the table):")
        for code, by_pid in disagreements:
            print(f"  Excl{code}: {by_pid}")
    print()

    for pid, cfg in CONFIG.items():
        pt = build_policy_tree(pid, cfg)
        top_walk, tree, uncovered = pt.top_walk, pt.tree, pt.uncovered
        nodes = walk_all(top_walk, tree)

        flagged = tag_garble(nodes, repair=(pid == "care_classic"))
        applied = apply_standard_table(nodes, table)
        chunk_ids = assign_chunk_ids(pid, top_walk, tree)
        dupes = {c for c in chunk_ids if chunk_ids.count(c) > 1}

        print_compact_tree(pid, top_walk, tree)
        def ident(n):
            return n.get("id", str(n.get("number")))
        print(f"    garble-flagged chunks: {len(flagged)}"
              + (f" ({[ident(n) for n in flagged]})" if flagged else ""))
        print(f"    standard-table titles applied: {len(applied)}"
              + (f" ({[ident(n) for n in applied]})" if applied else ""))
        print(f"    duplicate chunk_ids: {len(dupes)}")
        print(f"    uncovered lines (before first heading): {len(uncovered)}"
              + (f" -- e.g. p{uncovered[0][0]}: {uncovered[0][1]!r}" if uncovered else ""))
        print()


if __name__ == "__main__":
    main()
