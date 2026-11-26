"""E8: cheap automatic lint of the 65 final questions (no LLM, no frozen file edited). Heuristics, not truth: every flag has a reason in the CSV.
  short        question has fewer than 8 words
  no_verb      keyword-only: no verb / auxiliary / question word from a small lexicon and no '?'
  typo         a word that is neither in /usr/share/dict/words nor anywhere in the policy texts (question texts are NOT used, or a typo would vouch for itself), but is close (difflib >= 0.8) to a word that is
  vague_list   the gold answer points at a list or document set ('listed', 'the following', 'specified documents', ...) without enumerating (fewer than 2 commas/semicolons/colons after the phrase)
  asks_docs    the question asks which documents/papers/details are needed but the gold answer has no word 'document' / 'paper' / 'proof' / 'form'
Also reads eval/round2/final_sanity_flags.json (the owner's 3 flagged ids) and reports which of them the lint catches."""
import csv, difflib, json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
Q = list(csv.DictReader(open(ROOT / "eval/questions_v2_final.csv", encoding="utf-8")))
FLAGS = [f["qid"] for f in json.load(open(ROOT / "eval/round2/final_sanity_flags.json"))["flagged"]]
tok = lambda s: re.findall(r"[a-z]+", s.lower())
english = {w.strip().lower() for w in open("/usr/share/dict/words", encoding="utf-8", errors="ignore")}
vocab = set()
for line in open(ROOT / "data/parsed/passages.jsonl", encoding="utf-8"):
    vocab.update(tok(json.loads(line)["search_text"]))
known = english | vocab


def is_known(w):
    """A word is known if it, or the word with a plural / -ed / -ing / -s ending removed, is in the dictionary or the policy texts."""
    forms = {w, w[:-1], w[:-2], w[:-3] + "y", w[:-3], w[:-3] + "e", w[:-2] + "e", w[:-1] + "e"}
    return any(f in known for f in forms if len(f) >= 3) or w.endswith("s") and w[:-1] in known
VERBS = set("""is are was were be been being am do does did can could will would shall should may might must has have had what which who whom whose when where why how whether
covers covered covering pay pays paid payable claimed apply applies applied include includes included allow allows allowed get gets give gives change changes cancel renew renews need needs
require requires required mean means happen happens count counts start starts end ends stop stops take takes make makes use uses buy bought add adds remove work works qualify exceed vanish build increase increases
receive reach accept accepts reject rejects refuse offer offers provide provides state states say says apply wait waits tell see check find know want wanted like suffer suffered hurt admit admitted
decline declines send sends sent file files filed settle settles keep keeps lose lost move moves transfer port ported continue continues increase reduce reduces exclude excludes excluded
suppose think consider extend extends """.split())
VAGUE = re.compile(r"\b(listed|the following|specified (?:documents|details|items|papers)|prescribed|set of (?:documents|papers)|relevant documents|required documents|supporting documents|such documents|certain documents|the details|list of)\b", re.I)
ASKS_DOCS = re.compile(r"\b(documents?|papers?|proofs?|paperwork)\b|\bwhat (?:details|information)\b", re.I)
GOLD_DOCS = re.compile(r"document|paper|proof|form\b|certificate|bill|report|record|prescription|discharge", re.I)
rows = []
for q in Q:
    qt, gold, why = q["question"], q["expected_answer"], []
    words = qt.split()
    if len(words) < 8: why.append(f"short ({len(words)} words)")
    if not (set(tok(qt)) & VERBS) and "?" not in qt: why.append("no_verb (keyword-only)")
    for w in tok(qt):
        if len(w) >= 4 and not is_known(w):
            close = difflib.get_close_matches(w, known, n=1, cutoff=0.8)
            if close: why.append(f"typo '{w}' (did you mean '{close[0]}')")
    m = VAGUE.search(gold)
    if m and len(re.findall(r"[,;:]", gold[m.end():])) < 2: why.append(f"vague_list in gold: '{m.group(0)}' not followed by items")
    if ASKS_DOCS.search(qt) and not GOLD_DOCS.search(gold): why.append("asks_docs: question asks for documents/details but gold names none")
    rows.append(dict(qid=q["qid"], policy_id=q["policy_id"], style=q["style"], flagged_by_owner=int(q["qid"] in FLAGS), linted=int(bool(why)), reason="; ".join(why), question=qt))
out = [r for r in rows if r["linted"] or r["flagged_by_owner"]]
with open(ROOT / "eval/phase8/final_question_lint.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(out)
linted = [r["qid"] for r in rows if r["linted"]]
print("linted", len(linted), "of", len(rows)); print(linted)
print("owner-flagged caught by lint:", {q: q in linted for q in FLAGS})
for r in out: print(r["qid"], "|", r["reason"])
json.dump(dict(linted=linted, owner_flagged=FLAGS, union=sorted(set(linted) | set(FLAGS))), open(ROOT / "eval/phase8/excluded_ids.json", "w"), indent=1)
