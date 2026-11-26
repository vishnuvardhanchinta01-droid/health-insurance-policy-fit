#!/usr/bin/env python3
"""v2 Step 3 (a) plumbing: input files for the writer agents and checks of their output. No LLM here; the agents are Claude Code subagents.

  make   -> data/agent_io/v2_writer/RULES.md and NB-xxx.md (neighbourhood text only: no index, retrieval results or other questions)
  check  -> reads data/agent_io/v2_writer/NB-xxx.out.json, applies the mechanical writer rules, prints violations (also usable for the regenerate pass)
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
IO = ROOT / "data/agent_io/v2_writer"
NAMES = {"tata_medicare_plus": ("Tata AIG MediCare Plus", "Tata MediCare Plus"), "care_classic": ("Care Classic", "Care Classic"),
         "niva_reassure": ("Niva Bupa ReAssure", "Niva Bupa ReAssure"), "niva_aspire": ("Niva Bupa Aspire", "Niva Bupa Aspire")}
MIN_CONTENT_WORDS = 25
MULTI_EXEMPT = {"NB-aspire-07"}   # the writer reported that the readable chunks are on unrelated topics (multi_note in its output)
RULES = """# Question-writer rules (read all of it)

You write evaluation questions for a retrieval system over health-insurance policy documents. You see ONLY one neighbourhood: a few consecutive
chunks of one policy document (text may contain OCR noise). Do not read any other file, do not search the project, do not use the web or outside
knowledge. Everything you write must be supported by the neighbourhood text alone.

Write exactly TWO questions about the neighbourhood.
* Question 1 (style "plain" or "persona"): everyday wording, as a customer would ask. "persona" means a short first-person situation ("I am 58 and ...").
* Question 2 (style "keyword"): what a person would type into a search box: 3 to 8 words in total, ONE coherent topic, contains the policy name,
  no section numbers, no clause ids, no full sentence.

Rules for both:
1. Self-contained: the question names the policy (use the "name" given in the neighbourhood file) and makes sense without seeing any document.
   Never write "the above", "this clause", "the section", "the following" or similar references.
2. ONE question, one topic. No compound question with three parts (two closely linked parts are acceptable only if one chunk pair answers both).
3. Never assume a fact the text does not state. Example: if the text says "during hospitalization", do not ask about "outpatient". Every fact you put
   into a question must be stated in, or directly derivable from, the neighbourhood.
4. Do not copy more than 4 consecutive words from any chunk (a script checks this). Rephrase.
5. Avoid a bare yes/no question unless your expected answer states the condition ("Yes, provided that ...").
6. expected_answer: 1 to 3 sentences, using only the text. Include the figures, limits, conditions and exceptions the question needs.
7. support_ids: the ids of the chunks (as written in the [id] headings) that are NEEDED to give the expected answer; list only chunks you really use.
8. needs_multi: true only if the correct answer needs facts from 2 or more different chunks; false if one chunk is enough. If the file says
   MULTI REQUIRED, Question 1 must be a question whose answer truly combines two or more chunks (for example a rule in one chunk and a limit,
   definition, condition or list in another). If you cannot honestly do that, say so in the field "multi_note" and write the best question you can.
9. Skip chunks that are only headings or that are too garbled to read; never base a question on garbled text.

Output: write a JSON file (path given to you) with exactly this shape and nothing else:
{"neighbourhood_id": "...", "questions": [
  {"style": "plain|persona", "question": "...", "expected_answer": "...", "support_ids": ["id", ...], "needs_multi": true|false},
  {"style": "keyword", "question": "...", "expected_answer": "...", "support_ids": ["id", ...], "needs_multi": true|false}],
 "multi_note": ""}
"""


def load():
    return [json.loads(l) for l in open(ROOT / "eval/neighbourhoods_v2.jsonl", encoding="utf-8")]


def content_chunks(nb):
    return [c for c in nb["chunks"] if len(c["text"].split()) >= MIN_CONTENT_WORDS]


def multi_required(nb, k):
    return k % 2 == 1 and len(content_chunks(nb)) >= 2


def make():
    IO.mkdir(parents=True, exist_ok=True)
    (IO / "RULES.md").write_text(RULES)
    per = {}
    for nb in load():
        k = per[nb["policy_id"]] = per.get(nb["policy_id"], 0) + 1
        req = multi_required(nb, k)
        body = [f"# Neighbourhood {nb['neighbourhood_id']}", f"policy name to use in questions: {NAMES[nb['policy_id']][0]}  (keyword form: {NAMES[nb['policy_id']][1]})",
                "MULTI REQUIRED: yes" if req else "MULTI REQUIRED: no", ""]
        for c in nb["chunks"]:
            body += [f"## [{c['id']}]  (page {c['page']}, title: {c['title']})", c["text"], ""]
        (IO / f"{nb['neighbourhood_id']}.md").write_text("\n".join(body))
    print(len(load()), "neighbourhood files written to", IO)


def words(t):
    return re.findall(r"[a-z0-9]+", t.lower())


def longest_run(q, text):
    qw, tw = words(q), words(text)
    pos = {}
    for i, w in enumerate(tw):
        pos.setdefault(w, []).append(i)
    best = 0
    for i, w in enumerate(qw):
        for j in pos.get(w, []):
            k = 0
            while i + k < len(qw) and j + k < len(tw) and qw[i + k] == tw[j + k]:
                k += 1
            best = max(best, k)
    return best


REF = re.compile(r"\b(the above|this clause|the following|this section|the section|clause\s*\d|section\s*\d|\d+\.\d+)\b", re.I)


def violations(nb, out, k):
    """List of mechanical rule violations for one writer output (empty list = ok)."""
    v = []
    qs = out.get("questions", [])
    if len(qs) != 2:
        return ["need exactly 2 questions"]
    ids = {c["id"] for c in nb["chunks"]}
    name_ok = [n.lower() for n in NAMES[nb["policy_id"]]]
    for n, q in enumerate(qs, 1):
        text = q.get("question", "")
        if not any(nm in text.lower() for nm in name_ok):
            v.append(f"Q{n}: policy name missing")
        if REF.search(text):
            v.append(f"Q{n}: contains a reference or number pattern ({REF.search(text).group(0)})")
        run = max(longest_run(text, c["text"]) for c in nb["chunks"])
        if run > 4:
            v.append(f"Q{n}: copies {run} consecutive words from a chunk")
        if n == 2 and not 3 <= len(text.split()) <= 8:
            v.append(f"Q2: keyword question has {len(text.split())} words (3 to 8)")
        if n == 2 and (text.strip().endswith("?") or q.get("style") != "keyword"):
            v.append("Q2: must be keyword style, not a sentence")
        if not set(q.get("support_ids", [])) <= ids or not q.get("support_ids"):
            v.append(f"Q{n}: support_ids missing or not in the neighbourhood")
        if bool(q.get("needs_multi")) != (len(set(q.get("support_ids", []))) >= 2):
            v.append(f"Q{n}: needs_multi disagrees with the number of support_ids")
        if not q.get("expected_answer", "").strip():
            v.append(f"Q{n}: empty expected answer")
    if multi_required(nb, k) and not qs[0].get("needs_multi") and nb["neighbourhood_id"] not in MULTI_EXEMPT:
        v.append("MULTI REQUIRED but Q1 is single-chunk")
    return v


def check():
    per, bad = {}, {}
    for nb in load():
        k = per[nb["policy_id"]] = per.get(nb["policy_id"], 0) + 1
        p = IO / f"{nb['neighbourhood_id']}.out2.json"
        if not p.exists():
            p = IO / f"{nb['neighbourhood_id']}.out.json"
        if not p.exists():
            bad[nb["neighbourhood_id"]] = ["no output file"]
            continue
        try:
            out = json.load(open(p))
        except Exception as e:
            bad[nb["neighbourhood_id"]] = [f"invalid json: {e}"]
            continue
        v = violations(nb, out, k)
        if v:
            bad[nb["neighbourhood_id"]] = v
    print(len(bad), "neighbourhoods with violations")
    for k, v in bad.items():
        print(" ", k, v)
    json.dump(bad, open(IO / "violations.json", "w"), indent=1)


if __name__ == "__main__":
    {"make": make, "check": check}[sys.argv[1]]()
