#!/usr/bin/env python3
"""Phase 4 collect: verbatim gate (no LLM), one retry round, final data/params/<policy>.json, comparison.csv, sanity sheet.
  gate      read params/<policy>__<group>.out.json, check every quote, write params/<policy>__retry.json for the failures
  finalize  apply retry outputs (params/<policy>__retry.out.json), re-gate, failures -> not_stated; write data/params + comparison.csv + stats
  blind     compare the blind second extraction (params_blind) with data/params, write eval/phase456/params_disagreements.csv
  sanity    write eval/phase456/params_sanity_15.csv"""
import csv, json, random, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(Path(__file__).parent))
SCHEMA = json.load(open(Path(__file__).parent / "schema.json"))
IO = ROOT / "data/agent_io/phase456"
POLICIES = ("tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire")
STATUS = {"stated", "conditional", "not_stated", "in_table"}


def norm(t):
    return re.sub(r"\s+", " ", t).strip()


def chunk_table():
    ch = {}
    for p in POLICIES:
        for line in open(ROOT / "data/parsed/chunks" / f"{p}.jsonl", encoding="utf-8"):
            c = json.loads(line); ch[c["chunk_id"]] = c
    return ch


def load_outputs(policy, subdir="params", suffix=""):
    out = {}
    for g in SCHEMA["groups"]:
        p = IO / subdir / f"{policy}__{g}{suffix}.out.json"
        if p.exists():
            out.update(json.load(open(p)))
    return out


def entry_ok(e, ch, policy):
    if e.get("status") not in STATUS:
        return False, "bad status"
    if e["status"] == "not_stated":
        return True, ""
    c = ch.get(e.get("chunk_id", ""))
    if not c or c["policy_id"] != policy:
        return False, "chunk id not found in this policy"
    q = norm(e.get("quote", ""))
    if not q:
        return False, "empty quote"
    if q not in norm(c["text"]):
        return False, "quote is not a verbatim substring"
    return True, ""


def gate(policy, data, ch):
    bad = {}
    for f in SCHEMA["fields"]:
        ents = data.get(f, {}).get("entries")
        if not ents:
            bad[f] = [("missing field", {})]; continue
        for e in ents:
            ok, why = entry_ok(e, ch, policy)
            if not ok:
                bad.setdefault(f, []).append((why, e))
    return bad


def cmd_gate():
    ch = chunk_table()
    for p in POLICIES:
        data = load_outputs(p); bad = gate(p, data, ch)
        total = sum(len(v["entries"]) for v in data.values() if v.get("entries"))
        nb = sum(len(v) for v in bad.values())
        print(p, "fields", len(data), "entries", total, "failed", nb, list(bad))
        if bad:
            batch = json.load(open(IO / "params" / f"{p}__limits.json"))   # instructions text only
            chunks = {}
            for g in SCHEMA["groups"]:
                for c in json.load(open(IO / "params" / f"{p}__{g}.json"))["chunks"]:
                    chunks[c["id"]] = c
            fields = {f: SCHEMA["fields"][f]["description"] for f in bad}
            fails = {f: [{"problem": w, "your_entry": e} for w, e in v] for f, v in bad.items()}
            instr = batch["instructions"] + "\n\nRETRY: your earlier output for the fields below failed a script check (see 'problem'). Read the chunks again and re-output these fields only. Copy each quote exactly from the chunk text, character by character; if you cannot find a verbatim quote for a value, use status not_stated."
            json.dump({"instructions": instr, "policy": batch["policy"], "fields": fields, "previous_failures": fails, "chunks": list(chunks.values())},
                      open(IO / "params" / f"{p}__retry.json", "w"), indent=1, ensure_ascii=False)


def cmd_finalize():
    ch = chunk_table(); stats = {}; comp = {f: {} for f in SCHEMA["fields"]}
    for p in POLICIES:
        data = load_outputs(p); first_bad = gate(p, data, ch)
        n_first = sum(len(v["entries"]) for v in data.values() if v.get("entries") and v["entries"][0].get("status") != "not_stated" or v.get("entries")) if False else None
        total_checked = sum(1 for v in data.values() for e in v.get("entries", []) if e.get("status") != "not_stated")
        rp = IO / "params" / f"{p}__retry.out.json"
        if rp.exists():
            for f, v in json.load(open(rp)).items():
                if f in data and v.get("entries"):
                    data[f] = v
        final_bad = gate(p, data, ch)
        n_first_bad = sum(1 for f, v in first_bad.items() for w, e in v if e.get("status") != "not_stated")
        out = {"policy_id": p, "uin": next(c["uin"] for c in ch.values() if c["policy_id"] == p), "fields": {}}
        cnt = {"stated": 0, "conditional": 0, "in_table": 0, "not_stated": 0}
        for f in SCHEMA["fields"]:
            ents = data.get(f, {}).get("entries") or []
            clean = []
            bad_set = {id(e) for _, e in final_bad.get(f, [])}
            for e in ents:
                if id(e) in bad_set or entry_ok(e, ch, p)[0] is False:
                    clean.append({"value": "", "unit": "text", "applies_to": "all", "chunk_id": "", "page": None, "quote": "", "status": "not_stated",
                                  "note": f"extracted value failed the verbatim gate twice and was dropped: {str(e.get('value'))[:80]}"})
                    continue
                e = dict(e)
                if e["status"] != "not_stated":
                    c = ch[e["chunk_id"]]; e["page"] = c["page_start"]; e["source_doc"] = c["doc_type"]
                else:
                    e["page"] = None
                clean.append(e)
            if not clean:
                clean = [{"value": "", "unit": "text", "applies_to": "all", "chunk_id": "", "page": None, "quote": "", "status": "not_stated", "note": "agent returned nothing"}]
            for e in clean:
                cnt[e["status"]] += 1
            out["fields"][f] = {"entries": clean, "note": data.get(f, {}).get("note", "")}
            comp[f][p] = "; ".join(f"{e['value']} ({e['applies_to']})" if e["status"] != "not_stated" else "not stated" for e in clean)[:400]
        json.dump(out, open(ROOT / "data/params" / f"{p}.json", "w"), indent=1, ensure_ascii=False)
        fields_by_status = {s: 0 for s in cnt}
        for f, v in out["fields"].items():
            st = {e["status"] for e in v["entries"]}
            top = "stated" if "stated" in st else "conditional" if "conditional" in st else "in_table" if "in_table" in st else "not_stated"
            fields_by_status[top] += 1
        stats[p] = {"fields_by_status": fields_by_status, "entries_checked": total_checked, "first_pass_failures": n_first_bad,
                    "final_failures": sum(1 for f, v in final_bad.items() for w, e in v if e.get("status") != "not_stated"),
                    "gate_pass_first": round(1 - n_first_bad / max(1, total_checked), 4)}
        print(p, stats[p])
    json.dump(stats, open(ROOT / "eval/phase456/params_stats.json", "w"), indent=1)
    with open(ROOT / "data/params/comparison.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["field", *POLICIES])
        for fld in SCHEMA["fields"]:
            w.writerow([fld, *[comp[fld].get(p, "") for p in POLICIES]])


def nums(e_list):
    s = " ".join(str(e.get("value", "")) for e in e_list)
    return sorted(set(re.findall(r"\d[\d,\.]*", s.replace(",", ""))))


def cmd_blind():
    picked = json.load(open(IO / "params_blind_picked.json")); rows = []; agree = {}
    for p in POLICIES:
        main = json.load(open(ROOT / "data/params" / f"{p}.json"))["fields"]
        blind = load_outputs(p, "params_blind"); n = ok = 0
        for f in picked[p]:
            a = main[f]["entries"]; b = (blind.get(f) or {}).get("entries") or [{"status": "missing", "value": ""}]
            sa = {e["status"] != "not_stated" for e in a}; sb = {e["status"] != "not_stated" for e in b}
            same = (sa == sb) and (nums(a) == nums(b) if True in sa else True)
            n += 1; ok += same
            if not same:
                rows.append([p, f, "; ".join(f"{e['status']}:{e['value']}" for e in a)[:300], "; ".join(f"{e['status']}:{e['value']}" for e in b)[:300]])
        agree[p] = (ok, n); print(p, f"{ok}/{n}")
    with open(ROOT / "eval/phase456/params_disagreements.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["policy", "field", "main_extraction", "blind_extraction"]); w.writerows(rows)
    json.dump(agree, open(ROOT / "eval/phase456/params_agreement.json", "w"))


def cmd_sanity():
    ch = chunk_table(); rng = random.Random(11); pool = []
    for p in POLICIES:
        for f, v in json.load(open(ROOT / "data/params" / f"{p}.json"))["fields"].items():
            for e in v["entries"]:
                if e["status"] != "not_stated":
                    pool.append((p, f, e))
    rows = []; per = {p: [x for x in pool if x[0] == p] for p in POLICIES}
    pick = []
    for p in POLICIES:
        pick += rng.sample(per[p], 4 if p != POLICIES[-1] else 3)
    rng.shuffle(pick)
    for i, (p, f, e) in enumerate(pick, 1):
        rows.append({"item": i, "policy_id": p, "field": f, "value": e["value"], "applies_to": e["applies_to"], "status": e["status"], "page": e["page"],
                     "chunk_id": e["chunk_id"], "quote": e["quote"], "chunk_text": ch[e["chunk_id"]]["text"].strip(),
                     "your_verdict (ok / wrong value / wrong chunk)": "", "your_note": ""})
    with open(ROOT / "eval/phase456/params_sanity_15.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(len(rows), "rows")


{"gate": cmd_gate, "finalize": cmd_finalize, "blind": cmd_blind, "sanity": cmd_sanity}[sys.argv[1]]()
