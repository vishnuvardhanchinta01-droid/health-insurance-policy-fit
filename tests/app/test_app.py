"""App smoke tests (no LLM): the Streamlit script renders its three tabs without an exception; corrections become test rows (on temp files).
Run: PYTHONPATH=scripts .venv/bin/python -m pytest tests/app -q"""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from streamlit.testing.v1 import AppTest
from app import corrections_to_tests as C


def test_app_renders_three_tabs_and_footer():
    at = AppTest.from_file(str(ROOT / "scripts/app/app.py"), default_timeout=120).run()
    assert not at.exception
    assert [t.label for t in at.tabs] == ["Ask", "Reports", "Review"]
    assert any("not insurance advice" in w.value for w in at.warning)
    assert any("gst_individual_health_premium_rate" in c.value for c in at.caption)


def test_corrections_become_test_rows(tmp_path, monkeypatch):
    src, out = tmp_path / "c.jsonl", tmp_path / "t.csv"
    rows = [dict(queue_row=0, kind="correction", text="30 days", question="Q1?", policy="care_classic", reason="not_stated"),
            dict(queue_row=1, kind="this is right", text="fine", question="Q2?", policy="care_classic", reason="verifier_refusal")]
    src.write_text("\n".join(json.dumps(r) for r in rows))
    monkeypatch.setattr(C, "SRC", src); monkeypatch.setattr(C, "OUT", out)
    assert C.convert() == 1
    assert C.convert() == 0                                   # no duplicates on a second run
    got = list(csv.DictReader(open(out)))
    assert got[0]["question"] == "Q1?" and got[0]["corrected_answer"] == "30 days"
