#!/usr/bin/env python3
"""Download the policy documents listed in manifest.csv, hash them, read the UIN
from each one, and check that all documents of one policy show the same UIN.

Run from the project folder:
    python scripts/download_and_check.py                # download what is missing, then check everything
    python scripts/download_and_check.py --no-download  # only check files already in data/raw/
    python scripts/download_and_check.py --force        # download everything again

Files you download by hand go into data/raw/<policy_id>/ and are checked too.
Rows with auto=no in manifest.csv are never downloaded by the script.
"""
import argparse
import csv
import hashlib
import logging
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
MANIFEST = ROOT / "manifest.csv"
OUT = ROOT / "manifest_checked.csv"
UIN_RE = re.compile(r"\b[A-Z]{6,8}\d{5}V\d{6}\b")
for _name in ("pypdf", "fontTools"):
    logging.getLogger(_name).setLevel(logging.ERROR)  # harmless font warnings flood the terminal
UA = "policy-fit-assistant/0.1 (student research project; public policy documents)"


def read_manifest():
    with open(MANIFEST, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def download(url, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
    except urllib.error.HTTPError as e:
        return f"HTTP {e.code}"
    except Exception as e:  # network errors, timeouts, bad URLs
        return f"error: {e}"
    if not data:
        return "empty response"
    dest.write_bytes(data)
    return "ok"


def extract_text(path):
    """Return (text, pages, problem). pages is 0 for non-PDF files."""
    if path.suffix.lower() == ".pdf":
        head = path.read_bytes()[:5]
        if head != b"%PDF-":
            return "", 0, "not a PDF (probably an error page saved as .pdf)"
        try:
            from pypdf import PdfReader
        except ImportError:
            sys.exit("pypdf is missing. Run:  pip install -r requirements.txt")
        try:
            reader = PdfReader(str(path))
            pages = [(p.extract_text() or "") for p in reader.pages]
        except Exception as e:
            return "", 0, f"unreadable PDF ({e})"
        return "\n".join(pages), len(pages), ""
    return path.read_bytes().decode("utf-8", errors="ignore"), 0, ""


def guess_type(name):
    n = name.lower()
    if "cis" in n or "customer" in n:
        return "cis"
    if "rate" in n or "premium" in n:
        return "rate_chart"
    if "prospectus" in n:
        return "prospectus"
    if "wording" in n or "terms" in n or "policy" in n:
        return "wording"
    return "manual"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-download", action="store_true", help="only check files already present")
    ap.add_argument("--force", action="store_true", help="download again even if the file exists")
    args = ap.parse_args()

    rows = read_manifest()
    by_file = {(r["policy_id"], r["filename"]): r for r in rows if r["filename"]}
    failed = []

    if not args.no_download:
        for r in rows:
            if r["auto"].strip().lower() != "yes":
                continue
            dest = RAW / r["policy_id"] / r["filename"]
            if dest.exists() and not args.force:
                continue
            print(f"downloading {r['policy_id']}/{r['filename']} ... ", end="", flush=True)
            status = download(r["url"], dest)
            print(status)
            if status != "ok":
                failed.append((r, status))
            time.sleep(1)  # be polite to the insurers' servers

    # Check every file in data/raw, including ones saved by hand.
    records = []
    for pdir in sorted(p for p in RAW.glob("*") if p.is_dir() and not p.name.startswith((".", "_"))):
        for f in sorted(pdir.iterdir()):
            if f.name.startswith(".") or not f.is_file():
                continue
            meta = by_file.get((pdir.name, f.name), {})
            text, pages, problem = extract_text(f)
            uins = sorted(set(UIN_RE.findall(text)))
            records.append({
                "policy_id": pdir.name,
                "doc_type": meta.get("doc_type") or guess_type(f.name),
                "file": f.name,
                "source_url": meta.get("url", ""),
                "sha256": sha256(f),
                "bytes": f.stat().st_size,
                "pages": pages,
                "uins": " ".join(uins),
                "problem": problem,
                "checked_on": date.today().isoformat(),
            })

    # Per policy: group documents by UIN. A policy is usable when ONE UIN has
    # a wording, a CIS and a rate chart. (Majority vote is wrong when the insurer
    # has published a newer version and only some documents are updated.)
    print("\n=== UIN check: one UIN must have wording + CIS + rate chart ===")
    WORDING = {"wording", "wording_candidate"}
    for pid in sorted({r["policy_id"] for r in records}):
        docs = [r for r in records if r["policy_id"] == pid]
        print(f"\n{pid}")
        by_uin = {}
        for r in docs:
            if r["problem"]:
                print(f"   PROBLEM  {r['file']}: {r['problem']}")
                continue
            if not r["uins"]:
                print(f"   no UIN   {r['doc_type']:<18} {r['file']}  (cannot verify version)")
                continue
            for u in r["uins"].split():
                by_uin.setdefault(u, []).append(r)
        complete = []
        for u, rs in sorted(by_uin.items()):
            types = {r["doc_type"] for r in rs}
            has_w = bool(types & WORDING)
            missing = [name for name, ok in (("wording", has_w), ("cis", "cis" in types),
                                              ("rate_chart", "rate_chart" in types)) if not ok]
            status = "COMPLETE" if not missing else "missing " + ", ".join(missing)
            if not missing:
                complete.append(u)
            print(f"   UIN {u}  ->  {status}")
            for r in rs:
                pages = f"{r['pages']}p" if r["pages"] else "html/text"
                print(f"        {r['doc_type']:<18} {r['file']} ({pages})")
        if len(complete) == 1:
            print(f"   => usable set found: {complete[0]}")
        elif len(complete) > 1:
            print(f"   => more than one complete set ({', '.join(complete)}); pick the newest and drop the other")
        else:
            print("   => NO complete set yet. Find the missing documents for ONE of the UINs above.")

    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(records[0].keys()) if records else ["policy_id"])
        w.writeheader()
        w.writerows(records)
    print(f"\nWrote {OUT.relative_to(ROOT)} ({len(records)} files)")

    manual = [(r, "set to auto=no in manifest.csv") for r in rows if r["auto"].strip().lower() != "yes"]
    manual = [(r, why) for r, why in manual
              if not (r["filename"] and (RAW / r["policy_id"] / r["filename"]).exists())]
    manual = failed + manual
    if manual:
        print("\n=== Download these by hand in a browser ===")
        for r, why in manual:
            fn = r["filename"] or "(any filename)"
            print(f"- {r['policy_id']}  [{r['doc_type']}]  {why}")
            print(f"    open:  {r['url']}")
            print(f"    save:  data/raw/{r['policy_id']}/{fn}")
            if r["note"]:
                print(f"    note:  {r['note']}")
        print("\nThen run this script again with --no-download to check them.")


if __name__ == "__main__":
    main()
