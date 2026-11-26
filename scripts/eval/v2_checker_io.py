#!/usr/bin/env python3
"""v2 Step 3 (b): inputs for the checker agents (one fresh agent per neighbourhood, two questions each).
  make  -> data/agent_io/v2_checker/RULES.md, NB-xxx.q.md (neighbourhood text + the two questions, NO expected answers), NB-xxx.expected.md
  The checker first answers from the .q.md file alone (writes its own answers into its output file), THEN reads the .expected.md file and scores.
Takes the writer output .out2.json (regenerated) when it exists, else .out.json.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "eval"))
import v2_writer_io as W  # noqa: E402

CK = ROOT / "data/agent_io/v2_checker"
RULES = """# Checker rules

You check evaluation questions for health-insurance policy documents. Work in TWO stages, in this order. Use ONLY the files named in your task:
no other file, no search, no web, no outside knowledge.

STAGE 1. Read the neighbourhood file (NB-xxx.q.md): a few consecutive chunks of one policy document, and two questions. Answer each question yourself,
using only the neighbourhood text (1 to 3 sentences, state conditions and figures; if the text does not answer, say what is missing). Also note which
chunk ids you used. Immediately write these into your output JSON file (fields "own_answer", "own_support_ids" per question) BEFORE you open the second file.

STAGE 2. Only now read the expected-answer file (NB-xxx.expected.md). For each question compare with the writer's expected answer and support ids and score:
- answerable: yes (the neighbourhood fully answers every part of the question) / partly / no
- self_contained: 1-5 (5 = names the policy, understandable with no document in hand, no vague references)
- natural: 1-5 (5 = a real customer would ask it this way; a keyword query is judged as a search-box query)
- answers_match: yes if your own answer and the expected answer agree on every material fact (figures, limits, conditions, exceptions); otherwise no
- support_ids_ok: yes if the writer's support ids are exactly the chunks needed (no needed chunk missing, no unused chunk listed); otherwise no
- note: one short sentence if any score is below 5 or a field is no/partly

Output (one JSON file, path given in your task), exactly this shape:
{"neighbourhood_id": "...", "results": [
 {"q": 1, "own_answer": "...", "own_support_ids": ["id"], "answerable": "yes|partly|no", "self_contained": 1-5, "natural": 1-5,
  "answers_match": "yes|no", "support_ids_ok": "yes|no", "note": "..."},
 {"q": 2, ...}]}
"""


def writer_out(nb_id):
    for suffix in (".out2.json", ".out.json"):
        p = W.IO / (nb_id + suffix)
        if p.exists():
            return json.load(open(p))


def make():
    CK.mkdir(parents=True, exist_ok=True)
    (CK / "RULES.md").write_text(RULES)
    for nb in W.load():
        out = writer_out(nb["neighbourhood_id"])
        body = [f"# Neighbourhood {nb['neighbourhood_id']}", f"policy: {W.NAMES[nb['policy_id']][0]}", ""]
        for c in nb["chunks"]:
            body += [f"## [{c['id']}] (page {c['page']})", c["text"], ""]
        body += ["# Questions", ""]
        exp = ["# Writer's expected answers (read only after stage 1)", ""]
        for n, q in enumerate(out["questions"], 1):
            body.append(f"Q{n}: {q['question']}")
            exp += [f"Q{n} expected answer: {q['expected_answer']}", f"Q{n} support ids: {', '.join(q['support_ids'])}", f"Q{n} needs_multi: {q['needs_multi']}", ""]
        (CK / f"{nb['neighbourhood_id']}.q.md").write_text("\n".join(body) + "\n")
        (CK / f"{nb['neighbourhood_id']}.expected.md").write_text("\n".join(exp))
    print("checker inputs for", len(W.load()), "neighbourhoods in", CK)


if __name__ == "__main__":
    make()
