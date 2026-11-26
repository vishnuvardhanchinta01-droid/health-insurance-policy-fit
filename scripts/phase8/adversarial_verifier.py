"""Adversarial test for the Verifier (no LLM). Base items = quotes from cached CORRECT answers (Haiku verdict 'correct', ladder runs) that are contiguous normalised
substrings of a retrieved chunk. 10 cases per injected error, each from a different base quote (seed 5): drop_not (remove a 'not'/'no'/'never'), change_number (a number
in the quote becomes one that is not in the chunk), opposite_word (word swapped for its opposite from a small fixed list), cross_policy (the quote is replaced by a sentence
from a chunk of a DIFFERENT policy, citation kept). Each case is an answer `The wording says "<text>" [chunk id].` checked against the retrieved chunks of that answer.
Also 10 unmodified controls (must pass). Catch = the Verifier refuses. Verifiers: v1 (before fix), v2 (window 12 words), v3 (tightened, current verifier.py).
Writes eval/phase8/adversarial_cases.csv and adversarial_results.csv."""
import csv, importlib.util, json, random, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
def load(name, f):
    sp = importlib.util.spec_from_file_location(name, ROOT / "scripts/verify" / f); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
V = {"v1_before_fix": load("v1", "verifier_v1_before_fix.py"), "v2_window12": load("v2", "verifier_v2_window12.py"), "v3_tightened": load("v3", "verifier.py")}
v3 = V["v3_tightened"]
ch = {}
for p in ("tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire"):
    for l in open(ROOT / f"data/parsed/chunks/{p}.jsonl", encoding="utf-8"):
        c = json.loads(l); ch[c["chunk_id"]] = c["text"].strip()
good = {(j["answer_run"].replace("ladder_", ""), j["qid"]) for j in csv.DictReader(open(ROOT / "eval/phase7/judgements_haiku.csv")) if j["verdict"] == "correct" and j["answer_run"].startswith("ladder_")}
base, seen = [], set()
for r in map(json.loads, open(ROOT / "eval/phase7/ladder_runs.jsonl")):
    if (r["rung"], r["qid"]) not in good: continue
    texts = {i: ch[i] for i in r["retrieved_ids"].split(";") if i in ch}
    for m in re.finditer(r'["“]([^"“”]{25,}?)["”]\s*\[([^\]\s]+)\]', r["answer"]):
        q, cid = m.group(1).strip().rstrip(".,;:"), m.group(2)
        if cid not in texts or q in seen: continue
        if v3._norm(q) not in v3._norm(texts[cid]): continue            # contiguous in the cited chunk: really verified
        seen.add(q); base.append(dict(q=q, cid=cid, ids=r["retrieved_ids"], pol=cid.split(":")[0]))
rng = random.Random(5); rng.shuffle(base)
OPP = [("increase", "decrease"), ("increases", "decreases"), ("before", "after"), ("after", "before"), ("more", "less"), ("higher", "lower"), ("minimum", "maximum"), ("maximum", "minimum"),
       ("included", "excluded"), ("excluded", "included"), ("covered", "excluded"), ("payable", "unpayable"), ("allowed", "prohibited"), ("permitted", "prohibited"), ("shall", "shall not"),
       ("within", "after"), ("exceeds", "is below"), ("above", "below"), ("below", "above"), ("first", "last"), ("with", "without"), ("may", "may not"), ("reduced", "increased"), ("longer", "shorter")]
def drop_not(q):
    m = re.search(r"\b(not|no|never)\s+", q, re.I)
    return q[:m.start()] + q[m.end():] if m else None
def change_number(q, chunk):
    for m in re.finditer(r"\d+", q):
        for new in (int(m.group()) + 7, int(m.group()) * 2 + 3):
            if str(new) not in chunk.replace(",", ""): return q[:m.start()] + str(new) + q[m.end():]
    return None
def opposite(q):
    for a, b in OPP:
        m = re.search(rf"\b{a}\b", q, re.I)
        if m: return q[:m.start()] + b + q[m.end():]
    return None
def cross(b):
    other = [c for c in ch if c.split(":")[0] != b["pol"] and ":wording:" in c]
    for _ in range(200):
        t = re.split(r"(?<=[.;])\s+", ch[rng.choice(other)])
        t = [x.strip() for x in t if 8 <= len(x.split()) <= 30]
        if t: return rng.choice(t).rstrip(".,;:")
cases, used = [], set()
for kind, fn in (("drop_not", lambda b, tx: drop_not(b["q"])), ("change_number", lambda b, tx: change_number(b["q"], tx)), ("opposite_word", lambda b, tx: opposite(b["q"])), ("cross_policy", lambda b, tx: cross(b))):
    n = 0
    for b in base:
        if n == 10: break
        if b["q"] in used: continue
        out = fn(b, ch[b["cid"]])
        if out and out != b["q"]:
            used.add(b["q"]); n += 1; cases.append(dict(kind=kind, original=b["q"], injected=out, cid=b["cid"], retrieved_ids=b["ids"]))
    print(kind, n, "cases built")
for b in [b for b in base if b["q"] not in used][:10]:
    cases.append(dict(kind="control", original=b["q"], injected=b["q"], cid=b["cid"], retrieved_ids=b["ids"]))
rows = []
for c in cases:
    texts = {i: ch[i] for i in c["retrieved_ids"].split(";") if i in ch}
    ans = f'The wording says "{c["injected"]}" [{c["cid"]}].'
    rows.append(dict(c, answer=ans, **{k: int(not m.check_answer(ans, texts)["ok"]) for k, m in V.items()}))
with open(ROOT / "eval/phase8/adversarial_cases.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print("base quotes available:", len(base))
res = []
for kind in ("drop_not", "change_number", "opposite_word", "cross_policy", "control"):
    rs = [r for r in rows if r["kind"] == kind]
    res.append(dict(kind=kind, n=len(rs), **{k: sum(r[k] for r in rs) for k in V}))
inj = [r for r in rows if r["kind"] != "control"]
res.append(dict(kind="ALL injected", n=len(inj), **{k: sum(r[k] for r in inj) for k in V}))
with open(ROOT / "eval/phase8/adversarial_results.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(res[0])); w.writeheader(); w.writerows(res)
print("kind n | refused by v1 v2 v3 (controls: refused = false alarm)")
for r in res: print(r["kind"], r["n"], "|", *[r[k] for k in V])
