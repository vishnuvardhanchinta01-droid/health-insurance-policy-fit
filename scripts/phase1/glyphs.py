"""Rules v2 (F4): fold typographic ligature glyphs into plain letters.

Some PDFs (ABHI's, for one) store "fi", "fl", "ff" ... as one presentation-form character (U+FB00..U+FB06). The text then reads
"Deﬁnitions", "beneﬁt", "oﬀered": a search for "benefit" misses it, a heading regex for "Definition" misses it, and the character
looks like a glitch in a quoted answer. Folding is lossless for meaning (each glyph IS those letters) and touches nothing else:
NFKC would also rewrite "TM" signs, fractions and spaces, so only this table is used.
"""
LIGATURES = {"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl", "ﬅ": "st", "ﬆ": "st"}
_TABLE = str.maketrans(LIGATURES)


def fold_ligatures(text):
    return text.translate(_TABLE)
