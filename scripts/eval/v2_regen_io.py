#!/usr/bin/env python3
"""v2 Step 3 (b), regeneration: a rejected question is rewritten ONCE with the rejection reason; if it fails again it is dropped.
  tasks   -> data/agent_io/v2_regen/<policy>.tasks.md (what to rewrite, with the reason), reads data/agent_io/v2_checker/*.out.json
  merge   -> combines data/agent_io/v2_regen/<NB>.regen.json into data/agent_io/v2_writer/<NB>.out3.json (+ mechanical check)
  recheck -> checker inputs for only the rewritten questions: data/agent_io/v2_regen/<NB>.rq.md / .rexpected.md
"""
import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "eval"))
import v2_writer_io as W  # noqa: E402
import v2_checker_io as C  # noqa: E402

R = ROOT / "data/agent_io/v2_regen"
POL = {"tata": "tata_medicare_plus", "care": "care_classic", "reassure": "niva_reassure", "aspire": "niva_aspire"}


def rejections():
    out = {}
    for f in sorted(glob.glob(str(C.CK / "NB-*.out.json"))):
        o = json.load(open(f))
        for r in o["results"]:
            why = []
            if r["answerable"] != "yes":
                why.append(f"answerable={r['answerable']}")
            if r["natural"] <= 3:
                why.append(f"natural={r['natural']}")
            if r["self_contained"] <= 3:
                why.append(f"self_contained={r['self_contained']}")
            if r["answers_match"] != "yes":
                why.append("answers do not match")
            if why:
                out.setdefault(o["neighbourhood_id"], {})[r["q"]] = (", ".join(why), r.get("note", ""))
    return out


def tasks():
    R.mkdir(parents=True, exist_ok=True)
    rej = rejections()
    json.dump({k: {str(q): v for q, v in d.items()} for k, d in rej.items()}, open(R / "rejections.json", "w"), indent=1)
    by_pol = {}
    for nb, d in rej.items():
        by_pol.setdefault(nb.split("-")[1], []).append((nb, d))
    for pol, items in by_pol.items():
        lines = ["# Rewrite tasks", "", "For each neighbourhood below, rewrite ONLY the listed question(s) following " + str(ROOT / "data/agent_io/v2_writer/RULES.md") + ".",
                 "Each rewrite must differ clearly from the rejected version (new angle on the same neighbourhood if needed). For a keyword question: a natural search-box query a",
                 "real person would type, 4 to 8 words in total including the policy name, naming a concrete topic AND what they want (an amount, a condition, a period, an exclusion...).",
                 "A bare noun phrase like 'X benefit' is too vague. Do not use legal jargon. Output file per neighbourhood: " + str(R) + "/<NB>.regen.json with",
                 '{"neighbourhood_id": "...", "questions": [{"q": 1 or 2, "style": "plain|persona|keyword", "question": "...", "expected_answer": "...", "support_ids": ["id"], "needs_multi": true|false}]}',
                 "(only the rewritten questions). Read only the neighbourhood file named for each item.", ""]
        for nb, d in items:
            old = W_old(nb)
            lines.append(f"## {nb}  (neighbourhood file: {ROOT / "data/agent_io/v2_writer" / (nb + ".md")})")
            for q, (why, note) in sorted(d.items()):
                lines.append(f"- rewrite Q{q}. Rejected version: \"{old['questions'][q - 1]['question']}\". Reason: {why}. Checker note: {note}")
            lines.append("")
        (R / f"{pol}.tasks.md").write_text("\n".join(lines))
    print({p: len(i) for p, i in by_pol.items()}, "neighbourhoods;", sum(len(d) for d in rej.values()), "questions to rewrite")


def W_old(nb):
    return C.writer_out(nb)


def merge():
    per = {}
    for nbo in W.load():
        k = per[nbo["policy_id"]] = per.get(nbo["policy_id"], 0) + 1
        p = R / f"{nbo['neighbourhood_id']}.regen.json"
        if not p.exists():
            continue
        old = C.writer_out(nbo["neighbourhood_id"])
        new = json.load(open(p))
        qs = list(old["questions"])
        for q in new["questions"]:
            q = dict(q)
            n = q.pop("q")
            qs[n - 1] = q
        out = {"neighbourhood_id": nbo["neighbourhood_id"], "questions": qs, "regenerated": [q["q"] for q in new["questions"]]}
        json.dump(out, open(W.IO / f"{nbo['neighbourhood_id']}.out3.json", "w"), indent=1)
        v = [x for x in W.violations(nbo, out, k) if not x.startswith("MULTI REQUIRED")]
        print(nbo["neighbourhood_id"], "regenerated", out["regenerated"], "violations:", v)


def recheck():
    rej = rejections()
    for nb, d in rej.items():
        p = W.IO / f"{nb}.out3.json"
        if not p.exists():
            continue
        out = json.load(open(p))
        nbo = next(n for n in W.load() if n["neighbourhood_id"] == nb)
        body = [f"# Neighbourhood {nb}", f"policy: {W.NAMES[nbo['policy_id']][0]}", ""]
        for c in nbo["chunks"]:
            body += [f"## [{c['id']}] (page {c['page']})", c["text"], ""]
        body += ["# Questions", ""]
        exp = ["# Writer's expected answers (read only after stage 1)", ""]
        for q in out["regenerated"]:
            qq = out["questions"][q - 1]
            body.append(f"Q{q}: {qq['question']}")
            exp += [f"Q{q} expected answer: {qq['expected_answer']}", f"Q{q} support ids: {', '.join(qq['support_ids'])}", f"Q{q} needs_multi: {qq['needs_multi']}", ""]
        (R / f"{nb}.rq.md").write_text("\n".join(body) + "\n")
        (R / f"{nb}.rexpected.md").write_text("\n".join(exp))
    print("recheck inputs written")


if __name__ == "__main__":
    {"tasks": tasks, "merge": merge, "recheck": recheck}[sys.argv[1]]()
