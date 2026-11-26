"""Repeat runs: the cache-key salt (client.set_salt) and the exact binomial used for McNemar in scripts/eval/repeat_runs.py. No network."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "llm"))
sys.path.insert(0, str(ROOT / "scripts" / "eval"))
import client
import repeat_runs


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(client, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(client, "USAGE", tmp_path / "usage.csv")
    client.set_run("test")
    client.set_salt(None)
    yield
    client.set_salt(None)


def test_salt_makes_a_repeat_a_fresh_call_and_the_same_salt_a_cache_hit():
    client.FakeProvider.reset(["first", "second", "third"])
    assert client.generate("s", "u", provider="fake") == "first"
    assert client.generate("s", "u", provider="fake") == "first"          # no salt: cache hit
    client.set_salt("run2")
    assert client.generate("s", "u", provider="fake") == "second"         # new key, a real call
    assert client.generate("s", "u", provider="fake") == "second"         # same salt again: cache hit
    client.set_salt("run3")
    assert client.generate("s", "u", provider="fake") == "third"
    assert len(client.FakeProvider.calls) == 3


def test_no_salt_leaves_the_key_unchanged():
    payload = {"system": "s", "user": "u", "schema": None, "t": 0}
    assert client.RUN["salt"] is None
    k0 = client._key("fake", "fake", payload)
    client.set_salt("run2")
    client.set_salt(None)
    assert client._key("fake", "fake", payload) == k0


def test_exact_binomial_for_mcnemar():
    assert repeat_runs.binom_two_sided(0, 0) == 1.0
    assert repeat_runs.binom_two_sided(2, 6) == pytest.approx(0.6875)     # 4 of 6 vs 2 of 6
    assert repeat_runs.binom_two_sided(0, 10) == pytest.approx(2 / 1024)
    assert repeat_runs.binom_two_sided(5, 10) == 1.0
