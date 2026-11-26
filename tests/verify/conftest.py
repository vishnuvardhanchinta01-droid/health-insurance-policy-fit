"""Fake model for the critic tests: scripted JSON replies, no network, cache and usage log redirected to a temp folder."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "llm")); sys.path.insert(0, str(ROOT / "scripts" / "verify"))
import client


@pytest.fixture
def fake_llm(tmp_path, monkeypatch):
    """fake_llm(*replies) scripts one critic reply per call. A reply is a list of problems [(kind, answer_text, why), ...]; [] means "no problem found".
    Returns the list of recorded requests (system and user text of every call)."""
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    monkeypatch.setattr(client, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(client, "USAGE", tmp_path / "usage.csv")
    client.set_run("test")

    def script(*replies):
        client.FakeProvider.reset([json.dumps({"problems": [dict(kind=k, answer_text=t, why=w) for k, t, w in problems]}) for problems in replies])
        return client.FakeProvider.calls
    return script
