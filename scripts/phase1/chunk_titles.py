"""Phase 1, step 6: clean up node titles after the tree is built.

Two fixes, both applied to the tree (so the printed tree, the golden file and the chunks agree):

1. Wrapped headings. A heading that does not fit on one line continues on the next
   ("Section 5 - Claims Procedure and Claims" / "Payment"). The continuation is joined into the
   title only if it is BOLD like the heading, short, starts with a capital, and the title does not
   already end a sentence. Checked in the PDF's fonts, not guessed from the text.
2. Definition clauses. In a definitions section the "title" captured from the heading line is often
   the whole first sentence ("Inpatient Care means treatment for which ..."). The defined term
   (the words before "means" / "refers to" / "is the" ...) becomes the title. The full original
   line stays in the chunk text (heading_in_body), so no words are lost. If no term can be
   detected the title is left empty (title_quality = "none") rather than a sentence fragment.
"""
import re

DEF_SECTION_RE = re.compile(r"definition|defined terms", re.I)
VERB_RE = re.compile(r"\s+(?:means|mean|shall mean|shall have the meaning|refers? to|is defined as|"
                     r"are defined as|includes|is the|is an?|is one|is any|is that|are the|are)\b")
SENTENCE_END = re.compile(r"[.:;]$")
MAX_JOIN_LINES = 2
MAX_CONT_WORDS = 8


CONNECTORS = {"of", "and", "the", "to", "for", "in", "a", "an", "or", "on", "with", "under", "by",
              "from", "at", "as", "including", "include", "than", "that"}
LIST_MARKER = re.compile(r"^(\(?[A-Za-z0-9]{1,3}[.)]\s|[•▪\-–])")


def join_wrapped(node, heading_is_bold, bold, report):
    """Join a bold continuation line into node['title'] (and drop it from the body). Boldness alone
    cannot tell a wrapped heading from a sub-heading or a tagline directly below it, so the title
    must also look unfinished: it ends in a connector word ("... of the"), or the continuation is a
    single word ("Claims Procedure and Claims" / "Payment"). Boldness must not be definitely absent; where it
    cannot be read (None: OCR text that the PDF's own text layer does not match) the structural rule decides. Never joined: a continuation ending in
    ':' (a sub-heading), starting with a list marker, or already contained in the title."""
    for _ in range(MAX_JOIN_LINES):
        lines, pages = node.get("body_lines", []), node.get("body_pages", [])
        if not lines or not heading_is_bold or SENTENCE_END.search(node["title"].strip()):
            return
        first = lines[0].strip()
        cont = re.sub(r"\s+\d+\.$", "", first)  # "Liability 5." -> the 5. is the next list item
        words = cont.split()
        last = node["title"].split()[-1].lower().strip(",") if node["title"].split() else ""
        if (pages[0] != node["page"] or not words or len(words) > MAX_CONT_WORDS or not cont[:1].isupper()
                or cont.endswith(":") or LIST_MARKER.match(cont) or cont.lower() in node["title"].lower()
                or not (last in CONNECTORS or len(words) == 1)
                or bold.is_bold(pages[0], first) is False):  # None = cannot tell (OCR text vs text layer): allowed
            return
        report["joined"].append((node.get("id") or str(node["number"]), node["title"], cont))
        node["title"] = f"{node['title']} {cont}".strip()
        del lines[0], pages[0]
        if cont == first:  # the whole line became part of the heading: coverage counts it as a heading line
            node["extra_heading_lines"] = node.get("extra_heading_lines", 0) + 1
        if cont != first:  # the trailing list number belonged to the next item: leave it in the body
            lines.insert(0, first[len(cont):].strip())
            pages.insert(0, node["page"])


def defined_term(title):
    """The defined term in a definition-style title, or None if it cannot be detected."""
    m = VERB_RE.search(title)
    if m:
        term = title[:m.start()]
    elif ":" in title:
        term = title.split(":", 1)[0]
    else:
        # no verb, no colon: either already a plain term, or a long sentence fragment
        return "keep" if len(title.split()) <= 8 else None
    term = term.strip(" ,;:-–")
    n = len(term.split())
    if 1 <= n <= 8 and (term[:1].isupper() or term[:1].isdigit()) and not term.endswith(","):
        return term
    return None


MEANS_RE = re.compile(r"\bmeans?\b", re.I)
MAX_TITLE_WORDS = 20      # hard limit, enforced by chunk_guard
SENTENCE_TITLE_WORDS = 8  # a title ending in "." and longer than this is a sentence, not a heading
MAX_LABEL_WORDS = 12


def heading_label(title):
    """If `title` is body text rather than a heading, return (label, source) for a short replacement
    ("" when none can be made); return None if it is a proper heading and stays as it is.
    Body text = more than MAX_TITLE_WORDS words, contains 'means', two sentences, a full sentence, or a
    phrase over MAX_LABEL_WORDS words that does not end in ':'.
    Label = the part before a colon ("Lock the Clock: Your age is..."), else the first sentence when it is
    short enough ("Online sessions on Emotional Wellness. Can be availed only ..."), else nothing."""
    words = title.split()
    two_sentences = bool(re.search(r"[.;]\s+[A-Z]", title))
    full_sentence = title.rstrip().endswith(".") and len(words) > SENTENCE_TITLE_WORDS
    colon_tail = re.match(r"^([^:]{2,80}):\s+(\S.*)$", title)
    # a colon label only for LONG headings: "Optional Benefit : Room Rent and ICU Modification" is a
    # real (short) heading whose tail is the title, "Lock the Clock: Your age is locked at entry..." is not
    colon_label = (colon_tail and len(words) > MAX_LABEL_WORDS and len(colon_tail.group(1).split()) <= 8
                   and len(colon_tail.group(2).split()) >= 5)
    long_phrase = len(words) > MAX_LABEL_WORDS and (not title.rstrip().endswith(":") or len(words) > 16)
    if not (len(words) > MAX_TITLE_WORDS or MEANS_RE.search(title) or two_sentences or full_sentence
            or colon_label or long_phrase):
        return None
    if colon_label:
        return colon_tail.group(1).strip(), "label_before_colon"
    first = re.split(r"(?<=[.;])\s+(?=[A-Z])", title)[0].rstrip(".; ")
    if two_sentences and 2 <= len(first.split()) <= MAX_LABEL_WORDS and not MEANS_RE.search(first):
        return first, "first_sentence"
    return "", "undetected"


def trim_body_titles(top_walk, tree, report):
    """Headings that carry body text: keep the whole line in the chunk text, give the node a short
    label (or none). Not applied to top-level nodes (annexure titles are long but real), exclusion-code
    nodes, or definitions (handled by defined_term)."""
    def visit(children, in_defs):
        for n in children:
            if n.get("table"):  # F3 table node: its title is generated, not a heading line
                continue
            if not in_defs and ".Excl" not in n["id"] and not n.get("heading_in_body"):
                r = heading_label(n["title"])
                if r is not None:
                    label, source = r
                    report["body_titles"].append((n["id"], label, n["title"]))
                    n["heading_line"], n["heading_in_body"] = n["title"], True
                    n["title"], n["title_source"] = label, source
                    if not label:
                        n["title_quality"] = "none"
            visit(n["children"], in_defs)

    for sec in top_walk:
        visit(tree[sec["number"]], bool(DEF_SECTION_RE.search(sec["title"])))


def fix_titles(top_walk, tree, bold, report=None):
    report = report if report is not None else {}
    report.setdefault("joined", [])
    report.setdefault("defined", [])
    report.setdefault("no_term", [])
    report.setdefault("body_titles", [])

    def visit(children, in_defs):
        for n in children:
            if n.get("table"):
                continue
            if ".Excl" not in n["id"]:
                join_wrapped(n, bold.is_bold(n["page"], n["title"]) is not False, bold, report)
                if in_defs:
                    term = defined_term(n["title"])
                    if term is None:
                        n["heading_line"], n["heading_in_body"] = n["title"], True
                        report["no_term"].append((n["id"], n["title"]))
                        n["title"], n["title_quality"], n["title_source"] = "", "none", "undetected"
                    elif term != "keep" and n["title"].rstrip(": ") == term:
                        n["title"] = term  # "Standard Definitions:" -> just drop the colon
                    elif term != "keep":
                        n["heading_line"], n["heading_in_body"] = n["title"], True
                        report["defined"].append((n["id"], term, n["title"]))
                        n["title"], n["title_source"] = term, "defined_term"
            visit(n["children"], in_defs)

    for sec in top_walk:
        if isinstance(sec["number"], int) or sec["number"] == "Preamble":
            join_wrapped(sec, sec.get("bold") is not False, bold, report)
        visit(tree[sec["number"]], bool(DEF_SECTION_RE.search(sec["title"])))
    trim_body_titles(top_walk, tree, report)
    return report
