"""The replay app shows a recorded rewrite with 'Show sources' and the 'Show exact wording' toggle, falls back to the original when the rewrite is not ok, and lists the closest clauses for a
not-stated answer. Synthetic fixtures in temp files; no LLM. Run: PYTHONPATH=scripts .venv/bin/python -m pytest tests/app -q"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from streamlit.testing.v1 import AppTest

ID = "tata_medicare_plus:wording:3.Excl01"


def app(tmp_path, monkeypatch, per, rewrite):
    rec = dict(id="t", kind="clause question", question="Q?", profile={}, policy="tata_medicare_plus", recorded_at="2026-01-01T00:00:00", cfg={},
               result=dict(kind="answer", text="a", seconds=1.0, analysis={}, trace={}, per_policy=[per]))
    f = tmp_path / "runs.jsonl"; f.write_text(json.dumps(rec) + "\n")
    g = tmp_path / "rw.jsonl"; g.write_text(json.dumps(dict(id="t", index=0, rewrite=rewrite)) + "\n")
    monkeypatch.setenv("REPLAY_FILE", str(f)); monkeypatch.setenv("REWRITE_FILE", str(g))
    return AppTest.from_file(str(ROOT / "scripts/app/replay_demo.py"), default_timeout=60).run()


PER = dict(policy="tata_medicare_plus", answer=f"Answer: Original verified text. [{ID}]", refused=False, abstained=False, ids=[ID], verifier=dict(ok=True, reasons=[]))


def test_ok_rewrite_is_shown_with_sources_and_toggle(tmp_path, monkeypatch):
    rw = dict(ok=True, text="Plain words. [1]", sources=[dict(n=1, policy="Tata Medicare Plus", title="3.Excl01 PED", page=40, quotes=["exact words here"], text="t")])
    at = app(tmp_path, monkeypatch, PER, rw)
    assert not at.exception
    assert any("Plain words." in m.value for m in at.markdown) and not any("Original verified text" in m.value for m in at.markdown)
    assert [e.label for e in at.expander if e.label == "Show sources"] == ["Show sources"]
    at.toggle[0].set_value(True).run()
    assert any("Original verified text" in m.value for m in at.markdown)


def test_failed_rewrite_shows_the_original_and_the_reason(tmp_path, monkeypatch):
    at = app(tmp_path, monkeypatch, PER, dict(ok=False, reason="critic: changed_meaning: dropped not"))
    assert any("Original verified text" in m.value for m in at.markdown)
    assert any("Plain-language version not shown" in c.value for c in at.caption)


def test_not_stated_lists_closest_clauses(tmp_path, monkeypatch):
    per = dict(PER, answer="Not stated in the provided policy text.", abstained=True)
    at = app(tmp_path, monkeypatch, per, dict(ok=False, reason="not stated", closest=[dict(policy="Tata Medicare Plus", title="3.Excl01 PED", page=40, chunk_id=ID)]))
    assert any("Closest clauses I found" in m.value for m in at.markdown) and any("3.Excl01 PED, page 40" in m.value for m in at.markdown)
