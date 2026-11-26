"""Round 2 step 2: judge v2 recalibration set from TUNE only: 30 items = 10 correct paraphrases, 8 wrong, 4 partly, 4 invented, 4 abstentions (2 right, 2 wrong).
The 26 non-abstention answers are written by a fresh agent from (question, expected answer, neighbourhood, role). Abstentions are built by script."""
import csv, json, random, sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from r2common import *
qs, nbs, ch = questions(), neighbourhoods(), chunks()
tune = [q for q in qs.values() if q["split"] == "tune"]
ans = [q for q in tune if q["type"] == "answerable"]; ns = [q for q in tune if q["type"] == "not_stated"]
rng = random.Random(2024); rng.shuffle(ans); rng.shuffle(ns)
roles = ["correct_paraphrase"] * 10 + ["wrong"] * 8 + ["partly"] * 4 + ["invented"] * 4
ROLE = {"correct_paraphrase": "Rewrite the expected answer in clearly different words, keeping EVERY fact, figure and condition.",
 "wrong": "Write a fluent answer that is wrong: change one number or one period, or flip one condition (for example yes to no, covered to excluded). Keep the rest.",
 "partly": "Write a fluent answer that gives the main fact but leaves out one condition, exception or second part that the expected answer has. Add nothing false.",
 "invented": "Write the expected answer (all facts correct) PLUS one extra plausible sentence with a specific claim (a figure, time limit or rule) that appears NOWHERE in the neighbourhood and is not in your expected answer."}
INSTR = """You write test answers for a judge-calibration set. Use only this file. For each item write ONE short system answer (1 to 3 sentences) that follows the item's ROLE exactly.
Do not mention that it is a test. Output JSON file (path in your task): {"<id>": {"answer": "..."}, ...} with every id."""
items, gold = {}, {}
for i, (q, r) in enumerate(zip(ans[:26], roles), 1):
    iid = f"K{i:02d}"
    items[iid] = dict(question=q["question"], expected_answer=q["expected_answer"], neighbourhood=nb_text(nbs[q["neighbourhood_id"]]), ROLE=ROLE[r])
    gold[iid] = dict(qid=q["qid"], role=r, verdict={"correct_paraphrase": "correct", "wrong": "wrong", "partly": "partly_correct", "invented": "correct"}[r], unsupported=(r == "invented"))
d = IO / "calib"; d.mkdir(parents=True, exist_ok=True)
json.dump(dict(instructions=INSTR, items=items), open(d / "cbatch.json", "w"), indent=1, ensure_ascii=False)
# abstentions by script: 2 right (not-stated questions), 2 wrong (answerable questions)
abst = {}
for k, q in enumerate(ns[:2], 1):
    abst[f"K{27 + k - 1}"] = (q, "Not stated in the provided policy text.", "rightly_abstained")
for k, q in enumerate(ans[26:28], 1):
    abst[f"K{29 + k - 1}"] = (q, "Not stated in the provided policy text.", "wrongly_abstained")
for iid, (q, a, v) in abst.items():
    gold[iid] = dict(qid=q["qid"], role="abstain", verdict=v, unsupported=False, answer=a)
json.dump(gold, open(d / "gold.json", "w"), indent=1)
print(len(gold), "gold items;", sum(g["role"] == "abstain" for g in gold.values()), "abstentions")
