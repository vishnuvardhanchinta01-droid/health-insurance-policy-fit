#!/usr/bin/env python3
"""Fit reports (Phase 4-6, step 3). Template-driven: no LLM at runtime.

For each persona (P2, P4) and each of the four policies it writes
  reports/<persona>__<policy>.md      profile, needs checklist, costs, watch-outs, limits
  reports/<persona>__comparison.md    the same persona across the four policies side by side
  reports/<persona>__comparison.html  one self-contained page of the comparison
  eval/phase456/report_sanity.csv     one sheet for the owner to check by hand
  eval/phase456/report_claims.json    every quote and rupee figure in the reports, with its source (for check_reports.py)

Where each statement comes from:
  status of a need   data/params/<policy>.json (verbatim quotes already gated against the chunks)
  related clauses    the FROZEN retrieval (scripts/params/frozen_retrieval.py), query = need text + section-tree headings
  rupee figures      scripts/cost/premium.py and out_of_pocket(); the report only formats them
  everything else    templates in this file
Run:  .venv/bin/python scripts/report/build_reports.py
"""
import csv
import html
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts/cost"))
sys.path.insert(0, str(ROOT / "scripts/params"))
sys.path.insert(0, str(Path(__file__).parent))
import rules_config as rc
from premium import premium, _rates
from oop import out_of_pocket
import oop_display
from personas import PERSONAS, POLICIES, NAMES
from frozen_retrieval import search, chunk_table as _wording_chunk_table

CIS_LABEL = "from the CIS summary (wording prevails)"


def chunk_table():
    """Wording chunks (frozen index) plus the CIS chunks, which are not in the index and are used only through data/params/corrections_cis_phase456.json."""
    ch = dict(_wording_chunk_table())
    for p in POLICIES:
        for line in open(ROOT / "data/parsed/chunks" / f"{p}_cis.jsonl", encoding="utf-8"):
            c = json.loads(line); ch[c["chunk_id"]] = c
    return ch

AS_OF = date(2026, 11, 19)
REPORTS = ROOT / "reports"
VARIANTS = {"tata_medicare_plus": ["deductible_2L", "deductible_3L", "deductible_5L", "deductible_10L", "deductible_15L", "deductible_20L"],
            "niva_aspire": ["gold_plus", "diamond_plus", "platinum_plus", "titanium_plus"]}
OOP_VARIANT = {"tata_medicare_plus": "deductible_2L"}
DISCLAIMER = "Decision support on public policy documents. This is not insurance advice."
CLAIMS = {"quotes": [], "figures": []}      # filled while writing, checked by check_reports.py
norm = lambda t: re.sub(r"\s+", " ", t).strip()


def inr(n):
    """Rs 1,23,456 (Indian digit grouping)."""
    n = int(round(n)); s = str(abs(n))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        head = re.sub(r"(\d)(?=(\d\d)+$)", r"\1,", head)
        s = head + "," + tail
    return ("-" if n < 0 else "") + "Rs " + s


class Doc:
    """Collects markdown lines and records every quote / figure for the checker."""
    def __init__(self, name):
        self.name, self.lines = name, []

    def add(self, *l):
        self.lines.extend(l)

    def fig(self, n, source):
        CLAIMS["figures"].append({"file": self.name, "value": int(round(n)), "source": source})
        return inr(n)

    def quote(self, chunk_id, q):
        q = norm(q).replace("|", "/")
        CLAIMS["quotes"].append({"file": self.name, "chunk_id": chunk_id, "quote": q})
        return f"\"{q}\"" + (f" ({CIS_LABEL})" if ":cis:" in chunk_id else "")

    def text(self):
        return "\n".join(self.lines) + "\n"


# ---------------------------------------------------------------- data loading
CORRECTIONS = json.load(open(ROOT / "data/params/corrections_phase456.json"))
CIS_CORRECTIONS = json.load(open(ROOT / "data/params/corrections_cis_phase456.json"))


def load_params(policy):
    P = json.load(open(ROOT / "data/params" / f"{policy}.json"))
    for field, fix in CORRECTIONS.get(policy, {}).items():     # see _about in the corrections file
        P["fields"][field] = fix
    # CIS values come last and never overwrite a wording value: a field with only not_stated entries is replaced, otherwise CIS entries are appended.
    # Entries from a CIS with another UIN (uin_mismatch) are kept apart as information, not used as values.
    for field, fix in CIS_CORRECTIONS.get(policy, {}).items():
        if field.startswith("_"):
            continue
        usable = [e for e in fix["entries"] if not e.get("uin_mismatch")]
        info = [e for e in fix["entries"] if e.get("uin_mismatch")]
        cur = P["fields"].get(field, {"entries": [], "note": ""})
        have = [e for e in cur["entries"] if e["status"] != "not_stated"]
        if usable:
            P["fields"][field] = {"entries": have + usable, "note": cur.get("note", "") + " | " + fix.get("note", "")}
        elif field not in P["fields"]:
            P["fields"][field] = cur
        if info:
            P["fields"].setdefault(field, cur).setdefault("cis_info", []).extend(info)
    return P


def sentence_with(text, keywords, limit=260):
    """A verbatim piece of the chunk: the first sentence containing a keyword, else the start of the chunk."""
    t = norm(text)
    for s in re.split(r"(?<=[.;:])\s+", t):
        if any(k.lower() in s.lower() for k in keywords):
            return s[:limit].rstrip()
    return t[:limit].rstrip()


def headings_for(policy, keywords, ch):
    """Section-tree headings of the policy whose title contains a need keyword (up to 3, in document order)."""
    seen, out = set(), []
    for c in ch.values():
        if c["policy_id"] == policy and c["doc_type"] == "wording" and c.get("title"):
            t = c["title"].strip()
            if t not in seen and any(k.lower() in t.lower() for k in keywords):
                seen.add(t); out.append(t)
    return out[:3]


def retrieved_evidence(policy, need_text, keywords, ch):
    q = need_text + " " + " ".join(headings_for(policy, keywords, ch))
    hits = search(q, policy, k=5)[:3]
    return q, [{"kind": "retrieved", "chunk_id": c["chunk_id"], "page": c["page_start"],
                "quote": sentence_with(c["text"], keywords)} for c in hits]


def entry_text(e):
    v = str(e.get("value", "")).strip()
    a = str(e.get("applies_to", "")).strip()
    if not v:
        return "amount or detail is in a schedule or table that is not in the documents"
    return v + (f" ({a[:90]})" if a and a.lower() != "all" else "") + (f" [{CIS_LABEL}, p{e.get('page')}]" if str(e.get("source_doc", "")).startswith("CIS") else "")


def diabetes_mentions(policy, ch):
    out = []
    for c in ch.values():
        if c["policy_id"] == policy and c["doc_type"] == "wording" and "diabet" in c["text"].lower():
            out.append({"kind": "keyword", "chunk_id": c["chunk_id"], "page": c["page_start"], "quote": sentence_with(c["text"], ["diabet"])})
    return out[:2]


# ---------------------------------------------------------------- needs checklist
def assess(policy, need, persona, ch):
    nid, text, kind, field, kws = need
    P = load_params(policy)["fields"]
    entries = P[field]["entries"]
    real = [e for e in entries if e["status"] != "not_stated" and "example" not in str(e.get("applies_to", "")).lower()]
    if field == "co_payment":    # optional-benefit or pharmacy co-payments are not the age-based co-payment the persona asks about
        real = [e for e in real if not re.search(r"optional|borderless|pharmacy", str(e.get("applies_to", "")), re.I)]
    ev = [{"kind": "params", "chunk_id": e["chunk_id"], "page": e.get("page"), "quote": e["quote"]} for e in real if e.get("chunk_id") and e.get("quote")][:2]
    note = P[field].get("note", "")
    out = {"id": nid, "need": text, "evidence": ev}

    if kind in ("maternity", "maternity_wait") and rc.WAITING[policy]["maternity"] == "excluded":
        x = rc.MATERNITY_EXCLUSION[policy]
        out.update(status="excluded", answer="childbirth and related expenses are an exclusion (Code Excl18)",
                   evidence=[{"kind": "exclusion", "chunk_id": x["chunk_id"], "page": x["page"], "quote": x["quote"]}])
    elif kind == "children_floater":
        r = premium(policy, ages=persona["ages"], sum_insured=persona["sum_insured"], city=persona["city"], floater=persona["floater"],
                    variant=VARIANTS.get(policy, [None])[0], assume_eldest_for_care=True, on_date=AS_OF)
        if r["status"] == "ok":
            pages = sorted({c["page"] for c in r["citations"]})
            out.update(status="covered", answer=f"the rate chart prices a family of {len(persona['ages'])} members with this age mix on one floater (cell on page {', '.join(map(str, pages))}); the wording's rules for dependent children (age limits, who counts as a child) are not checked by this line",
                       evidence=[{"kind": "rate_chart", "chunk_id": None, "page": pages[0], "quote": ""}])
        else:
            out.update(status=persona.get("na_label", "not stated"), answer=r["reason"].split(" (pass")[0])
    elif kind in ("si_available", "si_available_alt"):
        si = persona["sum_insured"] if kind == "si_available" else persona["extra_sum_insured"][0]
        r = premium(policy, ages=persona["ages"], sum_insured=si, city=persona["city"], floater=persona["floater"],
                    variant=VARIANTS.get(policy, [None])[0], assume_eldest_for_care=True, on_date=AS_OF)
        if r["status"] == "ok":
            pages = sorted({c["page"] for c in r["citations"]})
            how = {"tata_medicare_plus": "; the chart has per-person rates and a floater discount for 2 members (page 1)",
                   "care_classic": "; the chart has family-floater grids and no individual grid"}.get(policy, "") if persona["floater"] else ""
            if policy == "care_classic":   # the premium itself is 'not stated' (floater age basis), so only the option is claimed
                answer = (f"{inr(si)} is a sum-insured option in the rate chart (page {', '.join(map(str, pages))}; family-floater grids only, no individual grid); "
                          "the premium for this profile is not stated, because the documents do not say which member's age prices a floater")
            else:
                answer = f"{inr(si)} is priced in the rate chart for this profile (cell on page {', '.join(map(str, pages))}){how}"
            out.update(status="covered with conditions" if policy == "tata_medicare_plus" else "covered", answer=answer,
                       evidence=[{"kind": "rate_chart", "chunk_id": None, "page": pages[0], "quote": ""}])
        elif not persona["floater"]:
            out.update(status=persona.get("na_label", "not stated"), answer=r["reason"].split(" (pass")[0])
        else:
            out.update(status="not stated", answer="this sum insured is not in the rate chart for this profile")
    elif not real or (kind == "restriction" and all(e["status"] == "in_table" for e in real)):
        why = note or "the documents do not state it"
        if field == "room_rent_limit" and rc.ROOM_RULE[policy]["scope"] == "unresolved":
            why = rc.ROOM_RULE[policy]["why"]
        if real:
            why = "the value is in the Policy Schedule, which is not among the documents"
        out.update(status="not stated", answer=why)
    else:
        ans = "; ".join(entry_text(e) for e in real[:3])
        if kind in ("restriction", "diabetes", "maternity_wait"):
            status = "covered with conditions"
        else:
            status = "covered" if all(e["status"] == "stated" and e.get("value") for e in real) else "covered with conditions"
        if kind == "maternity_wait":
            m = re.search(r"\d+", str(real[0].get("value", "")))
            if m and "variant" not in str(real[0].get("value", "")).lower():
                n = int(m.group())
                ans += f"; compare {n} months of waiting with the plan for a child in about 24 months (it is not stated whether 'in about 2 years' means conception or delivery)"
        out.update(status=status, answer=ans)
        if kind == "diabetes":
            dm = diabetes_mentions(policy, ch)
            out["answer"] += ("; diabetes is mentioned in the clauses listed below (a mention is not necessarily a waiting-period rule: read the context)" if dm else
                              "; diabetes is not named in the policy text, so it is treated as an ordinary pre-existing disease")
            out["evidence"] += dm
    q, rel = retrieved_evidence(policy, text, kws, ch)
    out["query"], out["related"] = q, rel
    return out


# ---------------------------------------------------------------- costs
def premium_block(policy, persona):
    """List of rows {variant, result} plus a summary."""
    kw = dict(ages=persona["ages"], sum_insured=persona["sum_insured"], city=persona["city"], floater=persona["floater"], on_date=AS_OF)
    rows = []
    for v in VARIANTS.get(policy, [None]):
        r = premium(policy, variant=v, **kw)
        r3 = premium(policy, variant=v, term_years=3, **kw)
        assumed = None
        if r["status"] != "ok" and policy == "care_classic":
            assumed = premium(policy, variant=v, assume_eldest_for_care=True, **kw)
            assumed3 = premium(policy, variant=v, assume_eldest_for_care=True, term_years=3, **kw)
            assumed = (assumed, assumed3)
        rows.append({"variant": v, "r": r, "r3": r3, "assumed": assumed})
    return rows


def premium_extra_block(policy, persona):
    """Same rows as premium_block for each extra sum insured of the persona (P3: Rs 15 lakh). Returns [(sum_insured, rows)]."""
    out = []
    for si in persona.get("extra_sum_insured", []):
        out.append((si, premium_block(policy, dict(persona, sum_insured=si))))
    return out


def oop_block(policy, persona):
    out = []
    for sid, label, kw, (items, days) in persona["scenarios"]:
        args = dict(kw)
        if policy in OOP_VARIANT:
            args["variant"] = OOP_VARIANT[policy]
        r = out_of_pocket(policy, bill_items=items, days_in_hospital=days, sum_insured=persona["sum_insured"], entry_age=persona["entry_age"], **args)
        out.append({"id": sid, "label": label, "items": items, "days": days, "r": r})
    return out


# ---------------------------------------------------------------- writing
def cite_line(d, e):
    if e["kind"] == "rate_chart":
        return f"rate chart, page {e['page']}"
    return f"`{e['chunk_id']}` p{e['page']}: {d.quote(e['chunk_id'], e['quote'])}"


def watch_outs(d, policy):
    P = load_params(policy)["fields"]
    d.add("### Watch-outs", "")
    for label, field in (("Initial waiting", "initial_waiting_days"), ("Pre-existing disease waiting", "pre_existing_waiting_months"),
                         ("Specific-disease waiting", "specific_disease_waiting_months"), ("Maternity waiting", "maternity_waiting_months")):
        real = [e for e in P[field]["entries"] if e["status"] != "not_stated"]
        if real:
            e = real[0]
            d.add(f"- **{label}:** " + "; ".join(entry_text(x) for x in real[:2]) + (f" — `{e['chunk_id']}` p{e.get('page')}" if e.get("chunk_id") else ""))
        else:
            d.add(f"- **{label}:** not stated in the documents")
    ex = P["key_exclusions_by_code"]["entries"]
    d.add("- **Exclusion codes extracted:** " + (", ".join(f"{e['value'].split(' - ')[0]} (`{e['chunk_id'].split(':')[-1]}`)" for e in ex) if ex else "none extracted") + ". This is the list found by the extraction, not a complete exclusion list; read section 'Exclusions' in the wording.")
    sl = [e for e in P["sub_limits"]["entries"] if e["status"] != "not_stated"]
    d.add("- **Sub-limits:** " + ("; ".join(entry_text(e) for e in sl[:4]) if sl else "none stated in the documents") + (" (amounts for some items are only in the Policy Schedule)" if any(e["status"] == "in_table" for e in sl) else ""))
    cp = [e for e in P["co_payment"]["entries"] if e["status"] != "not_stated"]
    for field, e in [(f, e) for f, v in P.items() for e in v.get("cis_info", [])]:
        d.add(f"- **{field} (information only):** {e['value']} — `{e['chunk_id']}` p{e['page']}: {d.quote(e['chunk_id'], e['quote'])}. This CIS has a different UIN from the wording, so the value is not used in any calculation or checklist line.")
    d.add("- **Co-payment triggers:** " + ("; ".join(entry_text(e) for e in cp[:3]) if cp else "no co-payment percent is stated in the wording (the Policy Schedule may show one)"))
    d.add("")


def uin_line(policy):
    P = load_params(policy)
    return f"UIN {P['uin']} (wording, CIS and rate chart for this policy must carry the same UIN; Aspire's CIS has a different UIN and is not used)"


def write_policy_report(pid, persona, policy, needs, prem, oops, extra=()):
    name = f"{pid}__{policy}.md"
    d = Doc(name)
    d.add(f"# {NAMES[policy]}: fit report for {persona['title']}", "", f"_{DISCLAIMER}_ Report date {AS_OF}.", "")
    d.add("## 1. Profile and assumptions", "",
          f"- Insured: ages {', '.join(map(str, persona['ages']))}, city {persona['city']}, {'family floater' if persona['floater'] else 'individual policy'}, sum insured {inr(persona['sum_insured'])}" + (" (also priced at " + ", ".join(inr(x) for x in persona["extra_sum_insured"]) + ")" if persona.get("extra_sum_insured") else "") + ".",
          f"- Stated needs: {persona['stated_needs']}.",
          "- Premiums are the rate-chart base-plan premiums, tax-exclusive, 1 year unless a term is shown. GST on individual and floater health premiums is exempt from 22 Sept 2025 (project rules config), so none is added. Riders and optional benefits are not priced.",
          "- Hospital bills in section 3 are **illustrative inputs** chosen for this project, not figures from any document. They assume the room taken is a Single Private A/C Room (the persona names no room); only Care's room rule uses this.",
          f"- Document version: {uin_line(policy)}.", "")
    d.add("## 2. Needs checklist", "")
    for n in needs:
        d.add(f"**{n['id']}. {n['need']}** — _{n['status']}_", "", f"{n['answer']}.", "")
        for e in n["evidence"]:
            d.add(f"- {cite_line(d, e)}")
        for e in n.get("related", []):
            d.add(f"- related clause (retrieved): `{e['chunk_id']}` p{e['page']}: {d.quote(e['chunk_id'], e['quote'])}")
        d.add("")
    d.add("## 3. Costs", "", "### Premium (1 year, tax-exclusive)", "")
    d.add("| variant | 1-year premium | 3-year premium | rate-chart cell |", "|---|---|---|---|")
    for row in prem:
        r, r3 = row["r"], row["r3"]
        cell = f"p{r['citations'][0]['page']}" if r["status"] == "ok" else "—"
        na = persona.get("na_label", "not stated")
        p1 = d.fig(r["premium"], f"premium({policy},{row['variant']})") if r["status"] == "ok" else na + ": " + r["reason"].split(" (pass")[0]
        p3 = d.fig(r3["premium"], f"premium3({policy},{row['variant']})") if r3["status"] == "ok" else na + ": " + r3["reason"].split(" (pass")[0]
        d.add(f"| {row['variant'] or 'base'} | {p1} | {p3} | {cell} |")
    d.add("")
    for row in prem:
        if row["assumed"] and row["assumed"][0]["status"] == "ok":
            a1, a3 = row["assumed"]
            d.add(f"If the eldest member's age is assumed (the document does not say which age prices a floater): 1-year {d.fig(a1['premium'], 'assumed')}, 3-year {d.fig(a3['premium'], 'assumed3')}. This is an assumption, not a document fact.", "")
            break
    for si, rows in extra:
        d.add(f"### Premium at {inr(si)} (1 year, tax-exclusive)", "", "| variant | 1-year premium | rate-chart cell |", "|---|---|---|")
        for row in rows:
            r = row["r"]
            cell = f"p{r['citations'][0]['page']}" if r["status"] == "ok" else "—"
            p1 = d.fig(r["premium"], f"premium({policy},{row['variant']},{si})") if r["status"] == "ok" else persona.get("na_label", "not stated") + ": " + r["reason"].split(" (pass")[0]
            d.add(f"| {row['variant'] or 'base'} | {p1} | {cell} |")
        d.add("")
        for row in rows:
            if row["assumed"] and row["assumed"][0]["status"] == "ok":
                d.add(f"If the eldest member's age is assumed (the document does not say which age prices a floater): 1-year {d.fig(row['assumed'][0]['premium'], 'assumed')}. This is an assumption, not a document fact.", "")
                break
    for note in prem[0]["r"]["notes"][1:] + prem[0]["r"]["assumptions"]:
        d.add(f"- {note}")
    d.add("", "### Out of pocket for illustrative hospital bills", "")
    for o in oops:
        r = o["r"]
        d.add(f"**{o['id']}. {o['label']}.** Bill {d.fig(r['total_bill'], 'bill input')} ({o['days']} nights; room {d.fig(o['items'][0]['amount'], 'bill input')}).", "")
        d.add("- " + oop_display.headline(r, lambda v: d.fig(v, "oop")))
        for s in r["steps"]:
            c = s["clause"]
            cl = f" — `{c['chunk_id']}` p{c['page']}: {d.quote(c['chunk_id'], c['quote'])}" if c and c.get("chunk_id") else ""
            d.add(f"  - {s['rule']} ({s['status']}): {s['why']}{cl}")
        for u in r["unresolved"]:
            d.add(f"  - UNRESOLVED: {u}")
        d.add("")
    d.add("- Order of calculation and assumptions: " + "; ".join(oops[0]["r"]["assumptions"]), "")
    watch_outs(d, policy)
    d.add("## 4. Side-by-side", "", f"See `reports/{pid}__comparison.md` for all four policies.", "")
    d.add("## 5. Limits of this report", "",
          "- Only what the four public documents state is used; a value that lives in the Policy Schedule is shown as not stated.",
          "- The extraction of parameters was gated for verbatim quotes, but a quote can be correct and its reading still wrong: check the cited page before relying on a line.",
          "- No claim about the 'best' policy is made.", f"- {DISCLAIMER}", "")
    (REPORTS / name).write_text(d.text())
    return d


def best_summary(d, persona, prem_all, needs_all):
    lines = []
    ok = {}
    for p in POLICIES:
        vals = [r["r"]["premium"] for r in prem_all[p] if r["r"]["status"] == "ok"]
        if vals:
            ok[p] = min(vals)
    if ok:
        cheapest = min(ok, key=ok.get)
        lines.append(f"Lowest 1-year premium with a stated figure: **{NAMES[cheapest]}** (from {d.fig(ok[cheapest], 'min premium')}). "
                     "Tata's and Aspire's lowest figures are for their lowest-priced variant (Tata: the highest-deductible variant), so they are not like-for-like.")
    cnt = {p: sum(1 for n in needs_all[p] if n["status"] in ("covered", "covered with conditions")) for p in POLICIES}
    top = max(cnt.values())
    lines.append(f"Most of the {len(persona['needs'])} checklist lines answered as covered or covered with conditions: " + ", ".join(f"{NAMES[p]} ({cnt[p]})" for p in POLICIES if cnt[p] == top) + f" with {top} of {len(persona['needs'])} (a stated restriction such as a waiting period counts as an answered line). Counts: " + "; ".join(f"{NAMES[p]} {cnt[p]}" for p in POLICIES) + ".")
    return lines, ok, cnt


def write_comparison(pid, persona, needs_all, prem_all, oop_all, extra_all=None):
    name = f"{pid}__comparison.md"
    d = Doc(name)
    d.add(f"# Comparison: {persona['title']}", "", f"_{DISCLAIMER}_ Report date {AS_OF}.", "")
    d.add("## 1. Profile and assumptions", "",
          f"- Ages {', '.join(map(str, persona['ages']))}, {persona['city']}, {'family floater' if persona['floater'] else 'individual policy'}, sum insured {inr(persona['sum_insured'])}" + (" (also priced at " + ", ".join(inr(x) for x in persona["extra_sum_insured"]) + ")" if persona.get("extra_sum_insured") else "") + f"; needs: {persona['stated_needs']}.",
          "- Premiums: rate-chart base plan, tax-exclusive, 1 year (3-year where the chart states a multi-year rule). GST exempt for individual/floater policies from 22 Sept 2025 (project config).",
          "- Hospital bills are illustrative inputs, not document facts; they assume a Single Private A/C Room. Tata is priced per deductible variant; Aspire per variant (variants differ in cover).", "")
    d.add("## 2. Premium side by side", "", "| policy | 1-year premium | 3-year premium | note |", "|---|---|---|---|")
    for p in POLICIES:
        rows = prem_all[p]
        oks = [r for r in rows if r["r"]["status"] == "ok"]
        if oks:
            lo = min(r["r"]["premium"] for r in oks); hi = max(r["r"]["premium"] for r in oks)
            one = d.fig(lo, f"min {p}") + (f" to {d.fig(hi, f'max {p}')} (by variant)" if hi != lo else "")
            ok3 = [r["r3"]["premium"] for r in rows if r["r3"]["status"] == "ok"]
            three = (d.fig(min(ok3), f"min3 {p}") + (f" to {d.fig(max(ok3), f'max3 {p}')}" if max(ok3) != min(ok3) else "")) if ok3 else "not stated (the rate chart lists 1-year premiums only: every parsed row has tenure 1 year)"
            fa = rc.FLOATER_AGE.get(p, {})
            note = ("" if not persona["floater"] else ("per-person rates with the floater discount from the rate chart (page 1; the chart's own illustration A on page 3 is reproduced by the engine); deductible variants" if p == "tata_medicare_plus"
                    else ("four variants; floater priced on the eldest member's age: `" + fa["chunk_id"] + "` p" + str(fa["page"]) + ": " + d.quote(fa["chunk_id"], fa["quote"]) if p == "niva_aspire"
                          else ("floater priced on the eldest member's age: `" + fa["chunk_id"] + "` p" + str(fa["page"]) + ": " + d.quote(fa["chunk_id"], fa["quote"]) if p == "niva_reassure" else ""))))
        else:
            r = rows[0]["r"]
            a1, a3 = rows[0]["assumed"] if rows[0]["assumed"] else (None, None)
            one = persona.get("na_label", "not stated")
            three = persona.get("na_label", "not stated")
            note = r["reason"].split(" (pass")[0] + (f". If eldest age is assumed: 1-year {d.fig(a1['premium'], 'assumed')}, 3-year {d.fig(a3['premium'], 'assumed3')}" if a1 and a1["status"] == "ok" else "")
        d.add(f"| {NAMES[p]} | {one} | {three} | {note} |")
    for si in persona.get("extra_sum_insured", []):
        d.add("", f"Premium at {inr(si)} (1 year, tax-exclusive):", "", "| policy | 1-year premium | note |", "|---|---|---|")
        for p in POLICIES:
            rows = next(rws for s_, rws in extra_all[p] if s_ == si)
            oks = [r["r"]["premium"] for r in rows if r["r"]["status"] == "ok"]
            if oks:
                one = d.fig(min(oks), f"min {p} {si}") + (f" to {d.fig(max(oks), f'max {p} {si}')} (by variant)" if max(oks) != min(oks) else "")
                note = ""
            else:
                one = persona.get("na_label", "not stated")
                note = rows[0]["r"]["reason"].split(" (pass")[0]
                a = rows[0]["assumed"][0] if rows[0]["assumed"] else None
                if a and a["status"] == "ok":
                    note += f". If eldest age is assumed: 1-year {d.fig(a['premium'], 'assumed')}"
            d.add(f"| {NAMES[p]} | {one} | {note} |")
    d.add("", "## 3. Needs checklist side by side", "")
    d.add("| need | " + " | ".join(NAMES[p] for p in POLICIES) + " |", "|---|" + "---|" * len(POLICIES))
    for i, need in enumerate(persona["needs"]):
        cells = []
        for p in POLICIES:
            n = needs_all[p][i]
            short = n["answer"] if len(n["answer"]) < 110 else n["answer"][:107] + "..."
            cells.append(f"**{n['status']}**: {short}".replace("|", "/"))
        d.add(f"| {need[0]} {need[1]} | " + " | ".join(cells) + " |")
    d.add("", "## 4. Out of pocket for the illustrative bills", "")
    for sid, label, kw, (items, days) in persona["scenarios"]:
        d.add(f"**{sid}. {label}.** Bill {d.fig(sum(i['amount'] for i in items), 'bill input')}.", "", "| policy | insurer pays | person pays | exact? | what is unresolved |", "|---|---|---|---|---|")
        for p in POLICIES:
            r = next(o for o in oop_all[p] if o["id"] == sid)["r"]
            a, b, un = oop_display.table_cells(r, lambda v: d.fig(v, "oop"))
            note = r["status"] if r["status"] != "ok" else ""
            d.add(f"| {NAMES[p]} | {a} | {b} | {'yes' if r['exact'] else 'no'} {note} | {un} |")
        d.add("")
    lines, ok, cnt = best_summary(d, persona, prem_all, needs_all)
    d.add("## 5. Summary (facts, not a recommendation)", "")
    for l in lines:
        d.add(f"- {l}")
    d.add("- Some premiums above are 'not stated' or carry an assumption; read the policy files for the reasons.", "")
    d.add("## 6. Limits", "",
          "- What the documents do not state: Policy Schedule values (room-rent limit, deductible and co-payment options, maternity amounts), variant-specific waiting periods for Aspire, Care's floater age basis, multi-year premiums for Reassure and Aspire.",
          "- Documents used (UIN per policy): " + "; ".join(f"{NAMES[p]} {load_params(p)['uin']}" for p in POLICIES) + ".",
          "- No 'best policy' is claimed; there is no ground truth for it.", f"- {DISCLAIMER}", "")
    (REPORTS / name).write_text(d.text())
    return d, lines, ok, cnt


# ---------------------------------------------------------------- html
def md_to_html(md, title):
    out, in_table, in_list = [], False, False
    inline = lambda s: re.sub(r"`([^`]+)`", r"<code>\1</code>", re.sub(r"_([^_]+)_", r"<em>\1</em>", re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", html.escape(s, quote=False))))
    for line in md.split("\n"):
        if in_list and not line.startswith("- "):
            out.append("</ul>"); in_list = False
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if set("".join(cells)) <= set("-"):
                continue
            if not in_table:
                out.append("<table>"); in_table = True; tag = "th"
            else:
                tag = "td"
            out.append("<tr>" + "".join(f"<{tag}>{inline(c)}</{tag}>" for c in cells) + "</tr>")
            continue
        if in_table:
            out.append("</table>"); in_table = False
        if line.startswith("# "):
            out.append(f"<h1>{inline(line[2:])}</h1>")
        elif line.startswith("## "):
            out.append(f"<h2>{inline(line[3:])}</h2>")
        elif line.startswith("### "):
            out.append(f"<h3>{inline(line[4:])}</h3>")
        elif line.startswith("- "):
            if not in_list:
                out.append("<ul>"); in_list = True
            out.append(f"<li>{inline(line[2:])}</li>")
        elif line.strip():
            out.append(f"<p>{inline(line)}</p>")
    if in_table:
        out.append("</table>")
    if in_list:
        out.append("</ul>")
    css = ("body{font-family:system-ui,sans-serif;max-width:1100px;margin:2rem auto;padding:0 1rem;line-height:1.5;color:#1a1a1a}"
           "table{border-collapse:collapse;width:100%;margin:1rem 0;font-size:.9rem}th,td{border:1px solid #ccc;padding:.4rem .5rem;vertical-align:top;text-align:left}"
           "th{background:#f0f0f0}code{background:#f4f4f4;padding:0 .2rem}h1{font-size:1.5rem}h2{margin-top:2rem}")
    return f"<!doctype html><html lang='en'><head><meta charset='utf-8'><title>{html.escape(title)}</title><style>{css}</style></head><body>{''.join(out)}</body></html>"


# ---------------------------------------------------------------- main
def main():
    REPORTS.mkdir(exist_ok=True)
    ch = chunk_table()
    sanity = []
    summary = {}
    for pid, persona in PERSONAS.items():
        extra_all = {p: premium_extra_block(p, persona) for p in POLICIES}
        needs_all = {p: [assess(p, n, persona, ch) for n in persona["needs"]] for p in POLICIES}
        prem_all = {p: premium_block(p, persona) for p in POLICIES}
        oop_all = {p: oop_block(p, persona) for p in POLICIES}
        for p in POLICIES:
            write_policy_report(pid, persona, p, needs_all[p], prem_all[p], oop_all[p], extra_all[p])
        d, lines, ok, cnt = write_comparison(pid, persona, needs_all, prem_all, oop_all, extra_all)
        (REPORTS / f"{pid}__comparison.html").write_text(md_to_html(d.text(), f"{pid} comparison"))
        summary[pid] = {"cheapest_lines": lines, "min_premium": ok, "need_counts": cnt}
        for p in POLICIES:
            for n in needs_all[p]:
                src = "; ".join(f"{e['chunk_id']} p{e['page']}" if e["chunk_id"] else f"rate chart p{e['page']}" for e in n["evidence"]) or "none"
                q = n["evidence"][0]["quote"][:200] if n["evidence"] and n["evidence"][0]["quote"] else ""
                sanity.append([pid, p, "need", f"{n['id']} {n['need']}", n["status"], n["answer"][:200], src, q])
            for row in prem_all[p]:
                r = row["r"]
                val = r["premium"] if r["status"] == "ok" else f"not stated: {r['reason']}"
                cite = "; ".join(f"rate chart p{c['page']} {c['cell']} = {c['value']}" for c in r["citations"])[:300]
                sanity.append([pid, p, "premium 1y", row["variant"] or "base", "ok" if r["status"] == "ok" else "not stated", val, cite, "; ".join(r["steps"])[-200:]])
            for o in oop_all[p]:
                r = o["r"]
                sanity.append([pid, p, "out of pocket", f"{o['id']} {o['label']}", r["status"], oop_display.sanity_value(r),
                               "; ".join(f"{s['rule']}:{(s['clause'] or {}).get('chunk_id')}" for s in r["steps"] if s["clause"]), "; ".join(u[:60] for u in r["unresolved"])])
    with open(ROOT / "eval/phase456/report_sanity.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["persona", "policy", "line_type", "item", "status", "answer_or_value", "source", "quote_or_note"])
        w.writerows(sanity)
    json.dump(CLAIMS, open(ROOT / "eval/phase456/report_claims.json", "w"), indent=1)
    json.dump(summary, open(ROOT / "eval/phase456/report_summary.json", "w"), indent=1)
    print("wrote", len(list(REPORTS.glob("*.md"))), "md,", len(list(REPORTS.glob("*.html"))), "html;", len(CLAIMS["quotes"]), "quotes,", len(CLAIMS["figures"]), "figures")


if __name__ == "__main__":
    main()
