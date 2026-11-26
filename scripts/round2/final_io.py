#!/usr/bin/env python3
"""Round 2 step 6 plumbing for the final test (no LLM here). Writers, checkers and the absence check are fresh Claude Code sub-agents.
  assign   -> eval/round2/final_assignments.json  (which neighbourhood gets which hard kind / multi-hop keyword / not-stated question; fixed rules, no randomness)
  make     -> data/agent_io/round2/final_writer/RULES.md and NF-xxx.md
  check    -> mechanical rule check of the writer outputs NF-xxx.out.json (and .out2.json for the rewrite pass)
"""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).parent.parent / "eval"))
from r2common import *
from v2_writer_io import NAMES, longest_run, REF

W = IO / "final_writer"
NBFILE = "eval/neighbourhoods_v2_final.jsonl"
HARD = {"tata_medicare_plus": ["numeric", "exception", "false_premise"], "care_classic": ["exception", "false_premise", "multi_hop"],
        "niva_reassure": ["false_premise", "multi_hop", "numeric"], "niva_aspire": ["multi_hop", "numeric", "exception"]}
NOT_STATED = {"tata_medicare_plus": 2, "care_classic": 1, "niva_reassure": 2, "niva_aspire": 1}
NUM = re.compile(r"\d[\d,]*(?:\.\d+)?|per cent|%")


def nbs():
    return neighbourhoods(NBFILE)


def content(nb):
    return [c for c in nb["chunks"] if len(c["text"].split()) >= 25]


def assign():
    A, taken = {}, set()
    for pol in POLICIES:
        mine = [n for n in nbs().values() if n["policy_id"] == pol]
        for kind in HARD[pol]:
            if kind == "numeric":
                key = lambda n: -len(NUM.findall(" ".join(c["text"] for c in n["chunks"])))
            elif kind == "multi_hop":
                key = lambda n: (-len(content(n)), -n["total_words"])
            elif kind == "exception":
                key = lambda n: (0 if n["category"].startswith(("exclusion", "waiting", "benefit")) else 1, -n["total_words"])
            else:
                key = lambda n: (0 if n["category"].startswith(("benefit", "waiting")) else 1, -n["total_words"])
            pick = sorted([n for n in mine if n["neighbourhood_id"] not in taken], key=key)[0]
            taken.add(pick["neighbourhood_id"]); A.setdefault(pick["neighbourhood_id"], {})["hard"] = kind
        free = sorted([n for n in mine if n["neighbourhood_id"] not in taken], key=lambda n: -n["total_words"])
        for n in free[:NOT_STATED[pol]]:
            A.setdefault(n["neighbourhood_id"], {})["not_stated"] = True
    multi = sorted([n for n in nbs().values() if len(content(n)) >= 3], key=lambda n: (-len(content(n)), n["neighbourhood_id"]))
    chosen = []
    for pol in POLICIES:                                    # at most 3 per policy, so the multi keyword questions spread over the policies
        chosen += [n for n in multi if n["policy_id"] == pol][:3]
    for n in chosen[:12]:
        A.setdefault(n["neighbourhood_id"], {})["q2_multi"] = True
    for nid in nbs():
        A.setdefault(nid, {})
    json.dump(A, open(R2 / "final_assignments.json", "w"), indent=1)
    print(len(A), "neighbourhoods;", sum("hard" in a for a in A.values()), "hard;", sum("not_stated" in a for a in A.values()), "not-stated;", sum("q2_multi" in a for a in A.values()), "multi keyword")


RULES = """# Question-writer rules, final test (read all of it)

You write evaluation questions for a retrieval system over health-insurance policy documents. You see ONLY one neighbourhood: a few chunks of one policy document
(text may contain OCR noise). Do not read any other file, do not search, no web, no outside knowledge. Everything you write must be supported by the neighbourhood text alone.
The file header tells you which items to write. ALWAYS write Q1 and Q2; write HARD and NOT_STATED only if the header says so.

Q1 (style "persona"): a short scenario about a person's situation, in everyday words ("My father was kept in hospital overnight after ..."). It must NOT use the policy's own
term for the central concept: paraphrase it (for example "stay overnight" instead of "hospitalization", "baby" instead of "newborn", "money back" instead of "reimbursement").
List the policy terms you avoided in "avoided_terms" (1 to 3 lower-case words or short phrases that appear in the neighbourhood text and NOT in your question). Keep the policy name in the question.
Q2 (style "keyword"): what a person types into a search box, 3 to 9 words, one topic, contains the policy name, not a full sentence, no question mark, no section numbers.
   Make it a little noisy where natural (a typo, a colloquial word, a missing letter) in about one case in three; do not make it unreadable.
   If the header says "Q2 MULTI REQUIRED: yes", Q2 must need facts from two or more chunks (for example a rule plus its limit, definition or exclusion); then needs_multi is true.
HARD (only if the header names a kind), written ABOUT A DIFFERENT FACT from Q1 and Q2 where possible; one question, full sentences allowed, policy name included:
   numeric: a scenario with amounts (a bill, a sum insured, a number of days) where the answer needs a calculation from figures STATED IN THE TEXT (a co-payment percentage, a sub-limit,
            a per-day cap, a waiting period in months). The question gives the amounts it needs; the expected answer shows the arithmetic step by step in digits and the result. Keep it
            to one or two operations. Put the arithmetic in "calc".
   exception: "when is X not covered / what are the exceptions to X" style; the expected answer lists the conditions or exceptions from the text.
   false_premise: the question assumes something the text contradicts or does not support (a plausible wrong belief); the expected answer first corrects the premise, then says what the text states.
   multi_hop: needs two or more chunks of different kinds (a benefit plus a condition, an exclusion or a definition); needs_multi true and at least 2 support_ids.
NOT_STATED (only if the header says so): ONE near-miss question that the policy does NOT answer although the neighbourhood is close to it (a specific number, provider, charge, age, or
   procedure that the text does not state), in everyday words, policy name included. Give "key_terms" (2 to 4 lower-case words/phrases that a text search would use to find the answer)
   and "why_absent" (one sentence). No expected answer. It must not be answerable from the neighbourhood.

Rules for every question:
1. Self-contained and names the policy (use the name in the header). Never write "the above", "this clause", "the section", "the following".
2. One topic. Never assume a fact the text does not state. Every fact in the question must be stated in, or derivable from, the neighbourhood (a false premise is the only exception, and the
   neighbourhood must contradict or not support it).
3. Do not copy more than 4 consecutive words from any chunk (a script checks this).
4. expected_answer: 1 to 4 sentences using only the text; figures, limits, conditions, exceptions included.
5. support_ids: ids (as in the [id] headings) of the chunks NEEDED for the expected answer; only chunks you really use. needs_multi is true exactly when 2 or more support_ids.
6. "difficulty": for Q1 and Q2 write "direct" if a reader could find the answer by matching the question's own words to one chunk, otherwise "indirect"; use "multi_hop" if needs_multi is true.
   HARD questions use their kind name.
7. Skip garbled text; never base a question on it.

Output: ONE JSON file (path given in your task), exactly this shape:
{"neighbourhood_id": "...", "avoided_terms": ["..."],
 "q1": {"style": "persona", "question": "...", "expected_answer": "...", "support_ids": ["id"], "needs_multi": false, "difficulty": "indirect"},
 "q2": {"style": "keyword", "question": "...", "expected_answer": "...", "support_ids": ["id"], "needs_multi": false, "difficulty": "direct"},
 "hard": null or {"kind": "...", "question": "...", "expected_answer": "...", "calc": "", "support_ids": ["id"], "needs_multi": true, "difficulty": "kind"},
 "not_stated": null or {"question": "...", "key_terms": ["..."], "why_absent": "..."}}
"""


def make():
    W.mkdir(parents=True, exist_ok=True)
    (W / "RULES.md").write_text(RULES)
    A = json.load(open(R2 / "final_assignments.json"))
    for nid, nb in nbs().items():
        a = A[nid]
        body = [f"# Neighbourhood {nid}", f"policy name to use in questions: {NAMES[nb['policy_id']][0]}  (keyword form: {NAMES[nb['policy_id']][1]})",
                f"Q2 MULTI REQUIRED: {'yes' if a.get('q2_multi') else 'no'}", f"HARD: {a.get('hard', 'none')}", f"NOT_STATED: {'yes' if a.get('not_stated') else 'no'}", ""]
        for c in nb["chunks"]:
            body += [f"## [{c['id']}]  (title: {c['title']})", c["text"], ""]
        (W / f"{nid}.md").write_text("\n".join(body))
    print(len(A), "writer files in", W)


def one_check(nb, out, a):
    v = []
    ids = {c["id"] for c in nb["chunks"]}
    names = [n.lower() for n in NAMES[nb["policy_id"]]]
    qs = [("q1", out.get("q1")), ("q2", out.get("q2"))] + ([("hard", out.get("hard"))] if a.get("hard") else []) + ([("not_stated", out.get("not_stated"))] if a.get("not_stated") else [])
    for n, q in qs:
        if not q:
            v.append(f"{n}: missing"); continue
        t = q.get("question", "")
        if not any(nm in t.lower() for nm in names): v.append(f"{n}: policy name missing")
        m = REF.search(t)
        alltext = " ".join(c["text"] for c in nb["chunks"])
        if m and not (n == "hard" and re.fullmatch(r"\d+\.\d+", m.group(0))) and not (re.fullmatch(r"\d+\.\d+", m.group(0)) and m.group(0) in alltext):   # a figure that is in the text (7.5 dioptres) is not a clause reference
            v.append(f"{n}: reference pattern {m.group(0)}")
        run = max(longest_run(t, c["text"]) for c in nb["chunks"])
        if run > 4: v.append(f"{n}: copies {run} consecutive words")
        if n != "not_stated":
            sup = set(q.get("support_ids", []))
            if not sup or not sup <= ids: v.append(f"{n}: support_ids missing or outside the neighbourhood")
            if bool(q.get("needs_multi")) != (len(sup) >= 2): v.append(f"{n}: needs_multi disagrees with support_ids")
            if not q.get("expected_answer", "").strip(): v.append(f"{n}: empty expected answer")
            if q.get("difficulty") not in ("direct", "indirect", "multi_hop", "numeric", "exception", "false_premise"): v.append(f"{n}: bad difficulty")
    if out.get("q2") and not (3 <= len(out["q2"]["question"].split()) <= 10 and not out["q2"]["question"].strip().endswith("?")): v.append("q2: not a 3-9 word keyword query")
    if out.get("q2") and a.get("q2_multi") and not out["q2"].get("needs_multi"): v.append("q2: MULTI REQUIRED but single-chunk")
    if out.get("q1"):
        t = out["q1"]["question"].lower()
        alltxt = " ".join(c["text"].lower() for c in nb["chunks"])
        av = [x for x in (out.get("avoided_terms") or []) if x.lower() in alltxt]      # terms the writer listed that are not in the text are ignored; at least one must remain
        if not av: v.append("q1: no avoided_terms")
        for term in av:
            if term.lower() in t: v.append(f"q1: uses the avoided term '{term}'")
            if term.lower() not in " ".join(c["text"].lower() for c in nb["chunks"]): v.append(f"q1: avoided term '{term}' is not in the neighbourhood text")
    if a.get("hard") and out.get("hard") and out["hard"].get("kind") != a["hard"]: v.append("hard: wrong kind")
    if a.get("hard") == "multi_hop" and out.get("hard") and len(set(out["hard"].get("support_ids", []))) < 2: v.append("hard: multi_hop needs 2+ support_ids")
    return v


def check():
    A = json.load(open(R2 / "final_assignments.json")); bad = {}
    for nid, nb in nbs().items():
        p = W / f"{nid}.out2.json"
        if not p.exists(): p = W / f"{nid}.out.json"
        if not p.exists(): bad[nid] = ["no output"]; continue
        try: out = json.load(open(p))
        except Exception as e: bad[nid] = [f"invalid json {e}"]; continue
        v = one_check(nb, out, A[nid])
        if v: bad[nid] = v
    print(len(bad), "neighbourhoods with violations")
    for k, v in bad.items(): print(" ", k, v)
    json.dump(bad, open(W / "violations.json", "w"), indent=1)


if __name__ == "__main__":
    {"assign": assign, "make": make, "check": check}[sys.argv[1]]()
