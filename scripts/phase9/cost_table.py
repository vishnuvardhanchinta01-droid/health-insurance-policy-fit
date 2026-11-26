#!/usr/bin/env python3
"""Writes eval/phase9/cost_benchmark_table.md from cost_benchmark.csv + cost_cases.json (no LLM).
  .venv/bin/python scripts/phase9/cost_table.py
Relative error = |answer - gold| / gold on the figure compared (premium, or insurer pays). Gold 0 with a non-zero answer counts as the >20% bin."""
import csv, json, math
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
CSV, CASES, TABLE = ROOT / "eval/phase9/cost_benchmark.csv", ROOT / "eval/phase9/cost_cases.json", ROOT / "eval/phase9/cost_benchmark_table.md"
NAMES = {"A": "A: LLM only", "C": "C: passages + parameters, no engine", "E": "E: agent + engine"}


def wilson(k, n, z=1.96):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def direction(ans, gold):
    return "overstated" if ans > gold else "understated"


def wrong_info(r, c):
    f = "premium" if c["kind"] == "premium" else "insurer_pays"
    ans, gold = json.loads(r["model_figures"]).get(f), c["gold"][f]
    if ans is None:
        return dict(fig=f.replace("_", " "), gold=gold, ans=None, err=None, bin="no figure", dir="no figure", share="")
    err = abs(ans - gold) / gold if gold else None
    b = ">20%" if (err is None or round(err, 6) > 0.2) else "5-20%" if round(err, 6) >= 0.05 else "<5%"
    share = ""
    if c["kind"] == "oop":
        p = json.loads(r["model_figures"]).get("person_pays")
        if p is not None and p != c["gold"]["person_pays"]:
            g = c["gold"]["person_pays"]
            share = direction(p, g) + (f" ({abs(p - g) / g:.0%})" if g else "")
    return dict(fig=f.replace("_", " "), gold=gold, ans=ans, err=err, bin=b, dir=direction(ans, gold), share=share)


def row(label, rs, cases):
    n, k = len(rs), sum(r["exact"] == "True" for r in rs)
    lo, hi = wilson(k, n)
    w = [wrong_info(r, cases[r["case"]]) for r in rs if r["exact"] != "True"]
    bins = [sum(x["bin"] == b for x in w) for b in ("<5%", "5-20%", ">20%")]
    return f"| {label} | {n} | {k} | {k / n:.0%} | {lo:.0%}-{hi:.0%} | {' / '.join(map(str, bins))} | {sum(x['dir'] == 'overstated' for x in w)} / {sum(x['dir'] == 'understated' for x in w)} |"


def main():
    cases = {c["id"]: c for c in json.load(open(CASES))}
    rows = list(csv.DictReader(open(CSV)))
    by = {s: [r for r in rows if r["system"] == s] for s in "ACE"}
    hdr = ["| system | cases | exact | exact rate | 95% Wilson CI | wrong: <5% / 5-20% / >20% | direction of wrong (over/under) |", "|---|---|---|---|---|---|---|"]
    out = ["## System table (all 20 cases)", ""] + hdr + [row(NAMES[s], by[s], cases) for s in "ACE"]
    ok = {r["case"] for r in by["E"] if r["e_tool_gap"] != "True"}
    out.append(row("E, tool-carriable cases only (post hoc)", [r for r in by["E"] if r["case"] in ok], cases))
    out += ["", f"Direction is for the figure compared (premium, or insurer pays for out-of-pocket cases). Relative error = |answer - gold| / gold. Wilson intervals are on n=20 (n={len(ok)} in the last row), so they are wide.", ""]
    out += ["## Same cases for every system", "", *hdr]
    for lab, keep in (("all 20 cases", None), (f"the {len(ok)} tool-carriable cases", ok)):
        for s in "ACE":
            out.append(row(f"{s}, {lab}", [r for r in by[s] if keep is None or r["case"] in keep], cases))
    ex = {s: {r["case"]: r["exact"] == "True" for r in by[s]} for s in "ACE"}
    ids = sorted(ex["E"])
    out += ["", f"Paired, same 20 cases: E exact where A is wrong on {sum(ex['E'][i] and not ex['A'][i] for i in ids)}, where C is wrong on {sum(ex['E'][i] and not ex['C'][i] for i in ids)}; "
            f"E wrong where A is exact on {sum(not ex['E'][i] and ex['A'][i] for i in ids)}, where C is exact on {sum(not ex['E'][i] and ex['C'][i] for i in ids)}. "
            f"All three exact on {sum(all(ex[s][i] for s in 'ACE') for i in ids)} cases; no system exact on {sum(not any(ex[s][i] for s in 'ACE') for i in ids)}.", ""]
    wrong = [r for r in rows if r["exact"] != "True"]
    out += [f"## Wrong answers ({len(wrong)})", "", "| case | sys | figure | gold | answer | rel. error | bin | direction | person's share |", "|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(wrong, key=lambda r: (r["case"], r["system"])):
        x = wrong_info(r, cases[r["case"]])
        fm = lambda v: "none" if v is None else f"{v:,.0f}"
        er = "n/a" if x["err"] is None else f"{x['err']:.1%}"
        bn = "n/a (gold 0)" if x["err"] is None and x["ans"] is not None else x["bin"]
        out.append(f"| {r['case']} | {r['system']} | {x['fig']} | {fm(x['gold'])} | {fm(x['ans'])} | {er} | {bn} | {x['dir']} | {x['share']} |")
    TABLE.write_text("\n".join(out) + "\n")
    print("\n".join(out[:16]))


main()
