"""Re-run the Verifier on the cached ladder answers (no LLM). Before = scripts/verify/verifier_v1_before_fix.py (the Verifier as it was), after = scripts/verify/verifier.py.
Passages = the chunk texts of retrieved_ids exactly as ask_policy builds them; question = the final-set question. Writes eval/phase8/verifier_rerun.csv and a reason breakdown."""
import csv, importlib.util, json, collections
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
def load(name, f):
    sp = importlib.util.spec_from_file_location(name, ROOT / "scripts/verify" / f); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
old, mid, new = load("v_old", "verifier_v1_before_fix.py"), load("v_mid", "verifier_v2_window12.py"), load("v_new", "verifier.py")
ch = {}
for p in ("tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire"):
    for l in open(ROOT / f"data/parsed/chunks/{p}.jsonl", encoding="utf-8"):
        c = json.loads(l); ch[c["chunk_id"]] = c["text"].strip()
Q = {r["qid"]: r["question"] for r in csv.DictReader(open(ROOT / "eval/questions_v2_final.csv", encoding="utf-8"))}
rows = []
for r in map(json.loads, open(ROOT / "eval/phase7/ladder_runs.jsonl")):
    texts = {i: ch[i] for i in r["retrieved_ids"].split(";") if i in ch}
    o = old.check_answer(r["answer"], texts); m2 = mid.check_answer(r["answer"], texts, question=Q[r["qid"]]); n = new.check_answer(r["answer"], texts, question=Q[r["qid"]])
    rows.append(dict(rung=r["rung"], qid=r["qid"], recorded_refused=int(r["refused"]), old_refused=int(not o["ok"]), mid_refused=int(not m2["ok"]), new_refused=int(not n["ok"]),
                     old_reasons=" | ".join(x[:3] for x in o["reasons"]), new_reasons=" || ".join(n["reasons"])))
with open(ROOT / "eval/phase8/verifier_rerun.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print("rung recorded old new | reasons old (answers with a (b) / (c) reason) -> new")
for rung in ("R0c", "R1", "R2", "R3", "R1a"):
    rs = [x for x in rows if x["rung"] == rung]
    def cnt(k, tag): return sum(tag in x[k] for x in rs)
    print(rung, sum(x["recorded_refused"] for x in rs), sum(x["old_refused"] for x in rs), "v2:", sum(x["mid_refused"] for x in rs), "v3:", sum(x["new_refused"] for x in rs), "| (a)", cnt("old_reasons", "(a)"), "(b)", cnt("old_reasons", "(b)"), "(c)", cnt("old_reasons", "(c)"), "->", "(a)", cnt("new_reasons", "(a)"), "(b)", cnt("new_reasons", "(b)"), "(c)", cnt("new_reasons", "(c)"))
for x in rows:
    if x["rung"] in ("R1", "R2") and x["new_refused"]: print(x["rung"], x["qid"], x["new_reasons"][:260].replace("\n", " "))
