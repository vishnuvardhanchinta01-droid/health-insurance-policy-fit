"""Phase 1, step 6: anchor exclusion clauses on their Excl code, tolerant of how the text layer breaks them.

In Tata's wording an exclusion looks like
    "vi. Treatment for, Alcoholism, drug or substance abuse or any addictive condition and consequences
     thereof. (Code- Excl 12)"                 <- title lines, THEN the code, at the end of the item
    "ii. Specified Disease/Procedure Waiting Period (Code- Excl 02):" + body lines   <- code after the title
    "x. Unproven treatments (Code- Excl" / "16):"                  <- the code itself wraps across lines
    "iii. Obesity/ Weight Control (Code-" / "Excl 06)"
so the code is not on the line that starts the clause, and a plain per-line regex either misses it
("Excl 06" spacing) or makes the title the LAST line only, pushing the first title lines into the body
of the previous clause.

merge_code_lines() works on one page of lines: for every code it finds the item marker (a roman numeral or
digit followed by a capitalised word) at most MAX_BACK lines before the code, joins marker..code into one
heading line and writes the code in canonical form "(Code- ExclNN)". Everything downstream (the tree pass)
then sees an ordinary one-line heading. Numbered lists inside an exclusion ("1. Obesity-related ...") do
not carry a code and are never merged, so they stay body text.
"""
import re

# "(Code- Excl 12)", "(Code -Excl13)", "Code–Excl08", soft hyphens, OCR "Exel"; may wrap after "Excl"
CODE_TOL = re.compile(r"\(?\s*Code\s*[-–—­]?\s*Ex[ce]l\s*[-–—­]?\s*(\d{1,2})\s*\)?\s*[:.]?",
                      re.I)
# an item marker: roman numeral (OCR also gives "|", "l" for i), a digit, or a dotted number ("6.13." in ReAssure,
# "5.1.12." in Aspire), a dot, then a capital letter
# rules v2: a lettered dotted number ("D.1.13." in ABHI) is an item marker too
ITEM_START = re.compile(r"^(?:[ivxlIVXL|]{1,6}|\d{1,2}(?:\.\d{1,2}){0,3}|[A-Z](?:\.\d{1,2}){1,4})\.?\s+[A-Z©]")
# Care writes some items as "(i) Pre-Existing Diseases: Code- Excl01": a parenthesised marker. Only the minimal mode uses
# it, to see that such a line already starts its own item (Tata's behaviour must not change).
PAREN_START = re.compile(r"^\([ivxlIVXL\d]{1,6}\)\s*[A-Z0-9©]")
# ... and "6.3. 30-day waiting period (Code- Excl03):": a dotted number followed by anything, not only a capital
DOTTED_START = re.compile(r"^(?:\d{1,2}(?:\.\d{1,2}){0,3}|[A-Z](?:\.\d{1,2}){1,4})\.\s+\S")
MAX_BACK = 10


def _code_spans(lines):
    """[(first_line, last_line, number)] for every code, including codes that wrap onto the next line."""
    spans, j = [], 0
    while j < len(lines):
        m = CODE_TOL.search(lines[j])
        if m:
            spans.append((j, j, m.group(1)))
            j += 1
            continue
        if j + 1 < len(lines):
            joined = lines[j] + " " + lines[j + 1]
            m = CODE_TOL.search(joined)
            if m and m.start() < len(lines[j]):  # it starts on line j and finishes on line j+1
                spans.append((j, j + 1, m.group(1)))
                j += 2
                continue
        j += 1
    return spans


def merge_code_lines(lines, minimal=False):
    """Returns the page's lines with each exclusion item merged into one heading line.

    minimal=True (Care, ReAssure, Aspire): only items whose code is NOT on the line that starts the item are
    merged ("9. Treatment for ... and" / "consequences thereof. (Code- Excl12)"). An item that already starts and
    ends with its code on one line is left exactly as extracted, so no other exclusion chunk changes its text."""
    spans = _code_spans(lines)
    out, i, prev_end = [], 0, -1
    plan = {}
    for first, last, num in spans:
        start = first
        first_line = lines[first].strip()
        line_starts_item = ITEM_START.match(first_line) or PAREN_START.match(first_line) or DOTTED_START.match(first_line)
        for k in range(first, max(prev_end, first - MAX_BACK - 1), -1):
            if minimal and line_starts_item:
                break  # the code line is the item's own first line: do not look back into another item
            if k > prev_end and ITEM_START.match(lines[k].strip()):
                start = k
                break
        prev_end = last
        if minimal and start == first and last == first:
            continue  # the code sits on the item's first line: nothing is split, leave the line alone
        plan[start] = (last, num)
    while i < len(lines):
        if i in plan:
            last, num = plan[i]
            merged = " ".join(l.strip() for l in lines[i:last + 1])
            merged = CODE_TOL.sub(f"(Code- Excl{int(num):02d}):", merged, count=1)
            out.append(merged)
            i = last + 1
        else:
            out.append(lines[i])
            i += 1
    return out


def anchor_rows(rows, minimal=False):
    """Apply merge_code_lines to every row (page) of a stripped document."""
    return [{**r, "text": "\n".join(merge_code_lines(r["text"].splitlines(), minimal))} for r in rows]
