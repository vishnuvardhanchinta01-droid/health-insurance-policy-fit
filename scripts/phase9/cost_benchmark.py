#!/usr/bin/env python3
"""E4: cost benchmark. Systems A (LLM only), C (retrieved passages + extracted parameters/rate rows, no engine, the model does the arithmetic),
E (the Phase 7 agent with the cost engine). Gold = the engine on the 20 cases of eval/phase9/cost_cases.json. Exact = within Rs 1.
  PYTHONPATH=scripts/cost:scripts/agent:scripts/llm:scripts .venv/bin/python scripts/phase9/cost_benchmark.py run [--systems A C E]
  PYTHONPATH=scripts/cost:... .venv/bin/python scripts/phase9/cost_benchmark.py score      (no LLM: labels error types, writes the csv and the table)
Every answer is saved to eval/phase9/cost_benchmark_raw.jsonl as soon as it exists; a rerun skips what is done (and the client caches calls).
"""
import csv, json, re, sys
from collections import Counter, defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
for sub in ("cost", "agent", "llm", "verify", "retrieval", "app", ""):
    sys.path.insert(0, str(ROOT / "scripts" / sub))
CASES = ROOT / "eval/phase9/cost_cases.json"
RAW = ROOT / "eval/phase9/cost_benchmark_raw.jsonl"
CSV = ROOT / "eval/phase9/cost_benchmark.csv"
TABLE = ROOT / "eval/phase9/cost_benchmark_table.md"
NAMES = {"tata_medicare_plus": "Tata AIG Medicare Plus", "care_classic": "Care Classic (Care Health)", "niva_reassure": "Niva Bupa ReAssure", "niva_aspire": "Niva Bupa Aspire"}
# inputs the agent's out_of_pocket tool schema cannot carry (it has no such field): tool-coverage gap, reported separately
E_GAP = {"pre_existing_months", "sum_insured_used"}


def question(c):
    nm = NAMES[c["policy"]]
    if c["kind"] == "premium":
        who = f"ages {c['ages']}" + (" (one family floater policy)" if len(c["ages"]) > 1 else " (individual policy)")
        var = f" Variant: {c['variant']}." if c["variant"] else ""
        return (f"What is the 1-year base-plan premium (rupees, before GST) of {nm} for {who} living in {c['city']}, sum insured Rs {c['sum_insured']:,}?{var} "
                "Give one number.")
    k = c["kwargs"]
    lines = "; ".join(f"{i['name']} ({i['category']}) Rs {i['amount']:,}" for i in c["bill_items"])
    extra = []
    if "entry_age" in k: extra.append(f"the eldest insured member's age when the policy was first bought was {k['entry_age']}")
    if k.get("room_type"): extra.append(f"room taken: {k['room_type']}")
    if k.get("pre_existing_months") is not None: extra.append(f"the claim is for a pre-existing disease and the policy has been in force for {k['pre_existing_months']} months")
    if k.get("sum_insured_used"): extra.append(f"Rs {k['sum_insured_used']:,} of the sum insured is already used this year")
    if k.get("variant"): extra.append(f"variant {k['variant']}")
    return (f"A person insured under {nm} (sum insured Rs {c['sum_insured']:,}) is admitted to hospital for {c['days_in_hospital']} days for an illness; the policy is {c['policy_age_days']} days old. "
            f"Bill: {lines}; total Rs {sum(i['amount'] for i in c['bill_items']):,}. Also: {'; '.join(extra) or 'nothing else'}. "
            "How much does the insurer pay and how much does the person pay (rupees)? Apply the policy's own rules.")


SCHEMA_PREM = {"type": "object", "properties": {"premium": {"type": "number"}, "working": {"type": "string"}}, "required": ["premium"]}
SCHEMA_OOP = {"type": "object", "properties": {"insurer_pays": {"type": "number"}, "person_pays": {"type": "number"}, "working": {"type": "string"}}, "required": ["insurer_pays", "person_pays"]}
SYS_A = "You answer cost questions about Indian health-insurance policies from your own knowledge only (no documents are given). Return JSON with the requested numbers and a short working. If unsure, still give your best number."
SYS_C = ("You answer cost questions about Indian health-insurance policies using ONLY the passages, parameters and rate rows given. Work the arithmetic out yourself and return JSON with the requested numbers "
         "and a short working. Policy rules that are not in the given material are not known to you.")


def material(c):
    """What C sees: retrieved passages and extracted parameters (OOP) or the rate-chart rows and zone/age rules (premium). Never an engine result."""
    import tools
    import rules_config as rc
    out = []
    if c["kind"] == "oop":
        r = tools.search_policy(c["policy"], "co-payment room rent proportionate deduction sum insured waiting period associated medical expenses", method="plain")
        out += [f"[passage {p['chunk_id']} p{p['page']}] {p['text']}" for p in r["passages"]]
        for fld in ("co_payment", "room_rent_limit", "initial_waiting_days", "pre_existing_waiting_months", "deductible"):
            g = tools.get_params(c["policy"], fld)
            out += [f"[parameter {fld} | {e.get('source')} | {e.get('chunk_id')}] {e.get('value')} | {str(e.get('quote'))[:400]}" for e in g.get("entries", []) if e.get("status") != "not_stated"]
    else:
        from premium import _rates
        z = rc.ZONES[c["policy"]]
        out.append(f"[zones] {json.dumps(z.get('cities', {}))} default zone: {z.get('default', 'single rate for all India')}")
        r = tools.search_policy(c["policy"], "reference of age for calculating the premium for family floater policy", method="plain")
        out += [f"[passage {p['chunk_id']} p{p['page']}] {p['text'][:700]}" for p in r["passages"][:2]]
        fam = "1A" if len(c["ages"]) == 1 else "2A"
        rows = [(k, v[0]) for k, v in _rates(c["policy"]).items() if k[0] == (c["variant"] or "base") and k[4] == c["sum_insured"] and k[2] in ("1A", "2A")]
        out.append("[rate chart rows: variant, zone, family type, age band, sum insured -> premium Rs, tax-exclusive, 1 year]")
        out += [f"{k[0]} | {k[1]} | {k[2]} | {k[3]} | {k[4]} -> {p}" for k, p in sorted(rows)]
    return "\n".join(out)


def load_raw():
    return [json.loads(l) for l in open(RAW)] if RAW.exists() else []


def save_raw(row):
    with open(RAW, "a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def e_profile(c):
    if c["kind"] == "premium":
        return {"ages": c["ages"], "city": c["city"], "sum_insured": c["sum_insured"]}
    k = c["kwargs"]
    return {"ages": [k.get("entry_age", 40)], "sum_insured": c["sum_insured"], "bill_items": c["bill_items"], "days_in_hospital": c["days_in_hospital"],
            "policy_age_days": c["policy_age_days"], **{x: k[x] for x in ("entry_age", "room_type", "variant", "pre_existing_months", "sum_insured_used") if x in k}}


def run(systems):
    import client
    from agent import run_agent
    cases = json.load(open(CASES))
    done = {(r["case"], r["system"]) for r in load_raw()}
    client.set_run("phase9_cost")
    for c in cases:
        for s in systems:
            if (c["id"], s) in done:
                continue
            q = question(c)
            schema = SCHEMA_PREM if c["kind"] == "premium" else SCHEMA_OOP
            try:
                if s == "A":
                    ans = client.generate(SYS_A, q, json_schema=schema, bulk=True)
                    row = dict(answer=ans)
                elif s == "C":
                    ans = client.generate(SYS_C, f"{q}\n\nMATERIAL:\n{material(c)}", json_schema=schema, bulk=True)
                    row = dict(answer=ans)
                else:
                    r = run_agent(f"cost-{c['id']}", q, e_profile(c))
                    row = dict(answer={"final": r["final"]}, tool_calls=[x["name"] for x in r["tool_calls"]], engine_results=[
                        {k: x.get(k) for k in ("premium", "insurer_pays", "person_pays", "exact", "error")} for x in r["results"] if x.get("premium") or x.get("insurer_pays") is not None or x.get("error")],
                        verifier_ok=r["verifier"]["ok"], seconds=r["seconds"],
                        search=[x.get("search") for x in r["results"] if "passages" in x])      # which search each clause search used (hyde / plain), as proof of the path
            except client.MaxCallsReached as e:
                print("STOPPED by the call cap at", c["id"], s, "|", e)
                remaining = [(x["id"], y) for x in cases for y in systems if (x["id"], y) not in done and (x["id"], y) != (c["id"], s)]
                print("done:", len(done), "remaining:", len(remaining) + 1)
                return
            save_raw(dict(case=c["id"], system=s, **row)); done.add((c["id"], s))
            print(c["id"], s, "saved", flush=True)


# ---------------- scoring (no LLM) ----------------
def close(a, b):
    return a is not None and b is not None and abs(a - b) <= 1.0


def alternatives(c):
    """{label: {field: value}} = the figures the engine gives under each WRONG rule."""
    from premium import premium
    from oop import out_of_pocket
    alts = {}
    if c["kind"] == "premium":
        base = lambda **o: premium(c["policy"], o.get("ages", c["ages"]), o.get("sum_insured", c["sum_insured"]), city=c["city"], zone=o.get("zone"), variant=c["variant"])
        g = c["gold"]["premium"]
        vals = {}
        for d in (-10, -5, 5, 10):
            r = base(ages=[max(0, a + d) for a in c["ages"]])
            if r["status"] == "ok": vals[f"age{d:+d}"] = r["premium"]
        alts["wrong_age_band"] = {"premium": [v for v in vals.values()]}
        alts["tax_added"] = {"premium": [round(g * 1.18), round(g * 1.05)]}
        zs = []
        for z in ("zone1", "zone2", "zone3", "zone4"):
            try:
                r = base(zone=z)
                if r["status"] == "ok": zs.append(r["premium"])
            except Exception:
                pass
        alts["wrong_zone"] = {"premium": zs}
        sis = []
        for si in (300_000, 500_000, 700_000, 1_000_000, 1_500_000, 2_000_000):
            try:
                r = base(sum_insured=si)
                if r["status"] == "ok": sis.append(r["premium"])
            except Exception:
                pass
        alts["wrong_sum_insured"] = {"premium": sis}
        if len(c["ages"]) > 1:
            alts["floater_as_sum_of_individuals"] = {"premium": [sum(premium(c["policy"], [a], c["sum_insured"], city=c["city"], variant=c["variant"])["premium"] or 0 for a in c["ages"])]}
        return alts
    k, g = c["kwargs"], c["gold"]
    total = g["total_bill"]
    args = (c["policy"], c["bill_items"], c["days_in_hospital"], c["policy_age_days"], c["sum_insured"])

    def eng(**o):
        kw = dict(k); kw.update(o)
        pa = o.pop("policy_age_days", None)
        a = list(args)
        if pa is not None: a[3] = pa
        r = out_of_pocket(*a, **{x: y for x, y in kw.items() if x != "policy_age_days"})
        return {"insurer_pays": r["insurer_pays"], "person_pays": r["person_pays"]} if r["insurer_pays"] is not None else None
    sched_big = {"eligible_room_rent_per_day": 10 ** 9}
    if k.get("entry_age", 0) >= 61 and c["policy"] == "care_classic":
        alts["copay_on_whole_bill"] = {"insurer_pays": min(total * 0.8, c["sum_insured"] - k.get("sum_insured_used", 0)), "person_pays": None}
        alts["copay_on_whole_bill"]["person_pays"] = total - alts["copay_on_whole_bill"]["insurer_pays"]
        alts["no_copay"] = eng(entry_age=45)
    alts["no_proportionate_deduction"] = eng(schedule=sched_big)
    if c["policy_age_days"] < 30:
        alts["waiting_period_ignored"] = eng(policy_age_days=400)
    if k.get("pre_existing_months") is not None:
        alts["waiting_period_ignored"] = eng(pre_existing_months=None)
    if k.get("sum_insured_used"):
        alts["sum_insured_cap_ignored"] = eng(sum_insured_used=0)
    alts["insurer_pays_whole_bill"] = {"insurer_pays": total, "person_pays": 0}
    return {a: v for a, v in alts.items() if v}


def label(c, ans):
    """Error type of a wrong answer: every wrong-rule alternative whose figures match the model's figures within Rs 1 (joined with '/': the same
    wrong figure arises under both rules); alternatives equal to the gold are skipped; none matches -> 'other'."""
    alts = alternatives(c)
    hits = []
    if c["kind"] == "premium":
        v = ans.get("premium")
        for lab, f in alts.items():
            if any(close(v, x) for x in f["premium"] if not close(x, c["gold"]["premium"])):
                hits.append(lab)
    else:
        ins, per = ans.get("insurer_pays"), ans.get("person_pays")
        g = c["gold"]
        for lab, f in alts.items():
            if close(f.get("insurer_pays"), g["insurer_pays"]) and close(f.get("person_pays"), g["person_pays"]):
                continue
            if close(ins, f.get("insurer_pays")) or close(per, f.get("person_pays")):
                hits.append(lab)
    return "/".join(hits) or "other"


def numbers_in(text):
    return [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text or "")]


def extract(c, system, row):
    a = row["answer"]
    if system in ("A", "C"):
        return {k: (a.get(k) if isinstance(a.get(k), (int, float)) else None) for k in (("premium",) if c["kind"] == "premium" else ("insurer_pays", "person_pays"))}
    nums = numbers_in(a.get("final", ""))
    g = c["gold"]
    if c["kind"] == "premium":
        hit = next((n for n in nums if close(n, g["premium"])), None)
        return {"premium": hit if hit is not None else (nums[0] if nums else None)}
    ins = next((n for n in nums if close(n, g["insurer_pays"])), None)
    per = next((n for n in nums if close(n, g["person_pays"])), None)
    return {"insurer_pays": ins, "person_pays": per}


def score():
    cases = {c["id"]: c for c in json.load(open(CASES))}
    rows, tbl = [], defaultdict(Counter)
    for r in load_raw():
        c = cases[r["case"]]
        got = extract(c, r["system"], r)
        exact = all(close(got.get(f), c["gold"][f]) for f in c["gold"] if f != "total_bill")
        refused = r["system"] == "E" and r["answer"]["final"].strip().upper().startswith("ASK:")
        err = "" if exact else ("no_figure" if refused or all(v is None for v in got.values()) else label(c, got))
        gap = bool(c["kind"] == "oop" and E_GAP & set(c["kwargs"]) and (c["kwargs"].get("pre_existing_months") is not None or c["kwargs"].get("sum_insured_used")))
        rows.append(dict(case=c["id"], kind=c["kind"], policy=c["policy"], tests=c["tests"], system=r["system"], exact=exact, error_type=err,
                         gold=json.dumps(c["gold"]), model_figures=json.dumps(got), e_tool_gap=gap if r["system"] == "E" else "",
                         tool_calls=" ".join(r.get("tool_calls", [])), final=(r["answer"].get("final") or r["answer"].get("working") or "").replace("\n", " ")[:400]))
    with open(CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    out = ["| system | cases | exact | exact rate | error types (wrong answers) |", "|---|---|---|---|---|"]
    for s, nm in (("A", "A: LLM only"), ("C", "C: passages + parameters, no engine"), ("E", "E: agent + engine")):
        rs = [x for x in rows if x["system"] == s]
        if not rs: continue
        ex = sum(x["exact"] for x in rs)
        errs = Counter(x["error_type"] for x in rs if not x["exact"])
        out.append(f"| {nm} | {len(rs)} | {ex} | {ex / len(rs):.0%} | {', '.join(f'{k} {v}' for k, v in errs.most_common()) or 'none'} |")
        if s == "E":
            ok = [x for x in rs if x["e_tool_gap"] is not True]
            out.append(f"| E, only cases whose inputs the agent's tool can carry (post hoc split) | {len(ok)} | {sum(x['exact'] for x in ok)} | {sum(x['exact'] for x in ok) / len(ok):.0%} | |")
    TABLE.write_text("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run(sys.argv[sys.argv.index("--systems") + 1:] if "--systems" in sys.argv else ["A", "C", "E"])
    else:
        score()
