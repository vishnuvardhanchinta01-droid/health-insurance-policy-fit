"""Replay app (no LLM): renders a recorded run, labels it as recorded, and imports no LLM client. The fixture is a synthetic record in a temp file (NOT eval/phase7/demo_runs.jsonl).
Run: PYTHONPATH=scripts .venv/bin/python -m pytest tests/app -q"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from streamlit.testing.v1 import AppTest


def test_replay_renders_recorded_label_and_makes_no_llm_import(tmp_path, monkeypatch):
    rec = dict(id="t", kind="clause question", question="Q?", profile={}, policy="care_classic", recorded_at="2026-01-01T00:00:00", cfg={"composer": "v3"},
               result=dict(kind="answer", text="a", seconds=1.0, analysis={}, trace={}, per_policy=[dict(policy="care_classic", answer="Synthetic test text.", refused=False, verifier=dict(ok=True, reasons=[]))]))
    f = tmp_path / "runs.jsonl"; f.write_text(json.dumps(rec) + "\n")
    monkeypatch.setenv("REPLAY_FILE", str(f))
    at = AppTest.from_file(str(ROOT / "scripts/app/replay_demo.py"), default_timeout=60).run()
    assert not at.exception
    assert any("RECORDED RUN" in i.value for i in at.info)
    assert any("Synthetic test text." in m.value for m in at.markdown)


def test_replay_script_imports_no_llm_code():
    src = (ROOT / "scripts/app/replay_demo.py").read_text()
    assert "import client" not in src and "from app import" not in src and "import assistant" not in src and "run_agent" not in src and "handle(" not in src
