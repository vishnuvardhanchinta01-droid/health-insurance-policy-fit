#!/usr/bin/env python3
"""Persona report tests (P1, P3 added in Phase 9; P2 and P4 must not change). No LLM. Needs reports/ built by scripts/report/build_reports.py.
Run:  .venv/bin/python tests/report/test_personas.py"""
import hashlib
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts/report"))
sys.path.insert(0, str(ROOT / "scripts/cost"))
from personas import PERSONAS, POLICIES
from premium import premium
import build_reports as br

D = date(2026, 11, 19)
RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append(ok)
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  {detail}"))


rd = lambda pid, p: (ROOT / "reports" / f"{pid}__{p}.md").read_text()

# 1. facts from eval/personas.md
P1, P3 = PERSONAS["P1"], PERSONAS["P3"]
check("P1 profile matches personas.md", P1["ages"] == [28] and P1["city"] == "Bengaluru" and P1["sum_insured"] == 1_000_000 and not P1["floater"] and P1["entry_age"] == 28)
check("P3 profile matches personas.md", P3["ages"] == [42, 39, 8, 5] and P3["city"] == "Pune" and P3["sum_insured"] == 1_000_000 and P3["extra_sum_insured"] == [1_500_000] and P3["floater"])
# 2. needs named in the task are present
f1 = " ".join(n[1] for n in P1["needs"]).lower()
f3 = " ".join(n[1] for n in P3["needs"]).lower()
check("P1 needs: co-pay, room rent, sub-limits, both waiting periods, cashless intimation", all(k in f1 for k in ("co-payment", "room-rent", "sub-limits", "initial waiting", "pre-existing", "intimation")), f1)
check("P3 needs: room-rent cap, 10 and 15 lakh floater, co-pay, waiting, children", all(k in f3 for k in ("room-rent cap", "rs 10 lakh", "rs 15 lakh", "co-payment", "initial waiting", "pre-existing", "children")), f3)
# 3. all four reports and a comparison exist for each new persona, each with the disclaimer
check("20 reports exist, all with the disclaimer", all("not insurance advice" in rd(pid, p) for pid in ("P1", "P3") for p in POLICIES + ("comparison",)))
# 4. Care has no individual grid: P1 says 'not available' with the engine's reason, no number
r = premium("care_classic", ages=[28], sum_insured=1_000_000, city="Bengaluru", floater=False, on_date=D)
t = rd("P1", "care_classic")
check("P1 Care premium is not available, reason printed, no guess", r["status"] == "not_stated" and "not available: the Care rate chart has no individual (1A) grid" in t, r["status"])
# 5. P3 Care floater age basis is not stated: not available; the assumption is labelled
t = rd("P3", "care_classic")
check("P3 Care premium not available; eldest-age figure labelled an assumption", "not available: the document does not state which member's age prices a floater" in t and "This is an assumption, not a document fact." in t)
# 6. figures equal the engine
rr = premium("niva_reassure", ages=[42, 39, 8, 5], sum_insured=1_000_000, city="Pune", floater=True, on_date=D)["premium"]
rr15 = premium("niva_reassure", ages=[42, 39, 8, 5], sum_insured=1_500_000, city="Pune", floater=True, on_date=D)["premium"]
t = rd("P3", "niva_reassure")
check("P3 ReAssure premiums at 10 and 15 lakh equal the engine", br.inr(rr) in t and br.inr(rr15) in t and rr15 > rr, (rr, rr15))
# 7. proportionate deduction shown for Care when an illustrative eligible room rent is supplied, labelled illustrative
t = rd("P3", "comparison")
check("P3 S2 labelled illustrative, Care figure present", "illustrative eligible room rent of Rs 10,000" in t and "not a document fact" in t and "Rs 1,41,333" in t)
# 8. persona-specific label does not leak into P2/P4
check("P2/P4 keep 'not stated' wording", all("na_label" not in PERSONAS[x] for x in ("P2", "P4")))
# 9. P2 and P4 reports are byte-identical to the frozen hashes
want = json.load(open(Path(__file__).parent / "p2_p4_sha256.json"))
got = {n: hashlib.sha256((ROOT / "reports" / n).read_bytes()).hexdigest() for n in want}
check("P2 and P4 reports byte-identical", got == want, [n for n in want if got[n] != want[n]])
# 10. the checker passes on all four personas
res = subprocess.run([sys.executable, str(ROOT / "scripts/report/check_reports.py")], capture_output=True, text=True)
check("check_reports.py passes (ids, quotes, figures, disclaimers)", res.returncode == 0, res.stdout[-300:])

print(f"{sum(RESULTS)}/{len(RESULTS)} passed")
sys.exit(0 if all(RESULTS) else 1)
