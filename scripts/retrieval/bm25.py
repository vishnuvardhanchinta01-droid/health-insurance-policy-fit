"""BM25 (Okapi) written out in full so every term can be explained in an interview. No external package.

score(q, d) = sum over query terms t of  idf(t) * tf * (k1 + 1) / (tf + k1 * (1 - b + b * len(d) / avg_len))
idf(t)      = ln(1 + (N - df + 0.5) / (df + 0.5))        (the "plus one" form, never negative)
Tokens: lower-case letters and digits; a short stop list is dropped; no stemming (a policy's own words matter).
"""
import math
import re
from collections import Counter

STOP = set("a an and are as at be by for from has have in is it its of on or that the this to was were will with".split())


def tokenize(text):
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOP]


class BM25:
    def __init__(self, docs, k1=1.5, b=0.75):
        """docs: list of strings. Index position = position in this list."""
        self.k1, self.b = k1, b
        self.tf = [Counter(tokenize(d)) for d in docs]
        self.len = [sum(c.values()) for c in self.tf]
        self.avg = sum(self.len) / max(1, len(docs))
        df = Counter()
        for c in self.tf:
            df.update(c.keys())
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def scores(self, query):
        q = tokenize(query)
        out = []
        for c, ln in zip(self.tf, self.len):
            s = 0.0
            for t in q:
                f = c.get(t)
                if f:
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * ln / self.avg))
            out.append(s)
        return out

    def top(self, query, k):
        sc = self.scores(query)
        order = sorted(range(len(sc)), key=lambda i: (-sc[i], i))
        return [(i, sc[i]) for i in order[:k]]
