"""Client tests, no network (FakeProvider). Run: .venv/bin/python -m pytest tests/llm -q
The live smoke test calls a real provider, so it runs only when asked: PFA_LIVE_TESTS=1 with GEMINI_API_KEY set."""
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "llm"))
import client


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(client, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(client, "USAGE", tmp_path / "usage.csv")
    client.set_run("test")
    client.RUN["sleep"] = 0.01


def test_cache_hit_makes_no_second_call():
    client.FakeProvider.reset(["hello"])
    assert client.generate("s", "u", provider="fake") == "hello"
    assert client.generate("s", "u", provider="fake") == "hello"      # script is empty: a second real call would raise
    assert len(client.FakeProvider.calls) == 1
    rows = client.USAGE.read_text().strip().splitlines()
    assert rows[-1].split(",")[4] == "1"                              # logged as cached


def test_retry_on_429(monkeypatch):
    n = {"k": 0}

    def flaky(system, user, schema, t, model):
        n["k"] += 1
        if n["k"] < 3:
            raise client.RateLimited()
        return {"text": "ok"}, 1, 1
    monkeypatch.setitem(client.ADAPTERS, "fake", (flaky, None))
    assert client.generate("s", "u", provider="fake") == "ok" and n["k"] == 3


def test_json_failure_is_retried_once():
    client.FakeProvider.reset(["not json", '{"a": 1}'])
    assert client.generate("s", "u", json_schema={"type": "object"}, provider="fake") == {"a": 1}
    client.FakeProvider.reset(["bad", "still bad"])
    with pytest.raises(client.LLMError):
        client.generate("s", "u2", json_schema={"type": "object"}, provider="fake")


def test_max_calls_stops_cleanly_and_resumes():
    client.set_run("test", max_calls=1)
    client.FakeProvider.reset(["a", "b"])
    assert client.generate("s", "q1", provider="fake") == "a"
    with pytest.raises(client.MaxCallsReached):
        client.generate("s", "q2", provider="fake")
    client.set_run("test", max_calls=1)                                # rerun: q1 comes from the cache, q2 gets the one call
    assert client.generate("s", "q1", provider="fake") == "a" and client.generate("s", "q2", provider="fake") == "b"


def test_fake_tool_loop():
    tools = [{"name": "add", "description": "x", "input_schema": {"type": "object"}}]
    client.FakeProvider.reset([{"text": "", "tool_calls": [{"name": "add", "input": {"a": 1}}]}, {"text": "done", "tool_calls": []}])
    msgs = [{"role": "user", "content": "go"}]
    r = client.chat_with_tools(msgs, tools, provider="fake")
    assert not r["final"] and r["tool_calls"][0]["name"] == "add"
    msgs += [{"role": "assistant", "content": "", "tool_calls": r["tool_calls"]}, {"role": "tool", "name": "add", "content": "2"}]
    assert client.chat_with_tools(msgs, tools, provider="fake")["final"]


def test_cli_tool_protocol_parses_and_retries(monkeypatch):
    tools = [{"name": "add", "description": "x", "input_schema": {"type": "object"}}]
    outs = iter([{"text": "garbage"}, {"text": '{"action":"tool","name":"add","input":{"a":2}}'}])
    monkeypatch.setitem(client.ADAPTERS, "claude_cli", (None, lambda m, t, mod: (next(outs), 1, 1)))
    r = client.chat_with_tools([{"role": "user", "content": "go"}], tools, provider="claude_cli")
    assert r["tool_calls"] == [{"name": "add", "input": {"a": 2}}]


def test_cli_tool_protocol_rejects_unknown_tool(monkeypatch):
    tools = [{"name": "add", "description": "x", "input_schema": {"type": "object"}}]
    monkeypatch.setitem(client.ADAPTERS, "claude_cli", (None, lambda m, t, mod: ({"text": '{"action":"tool","name":"nope","input":{}}'}, 1, 1)))
    with pytest.raises(client.LLMError):
        client.chat_with_tools([{"role": "user", "content": "go"}], tools, provider="claude_cli")


@pytest.mark.skipif(not (os.environ.get("PFA_LIVE_TESTS") == "1" and os.environ.get("GEMINI_API_KEY")),
                    reason="live provider call: runs only with PFA_LIVE_TESTS=1 and GEMINI_API_KEY set")
def test_live_smoke_gemini():
    assert "ok" in client.generate("Answer with one word.", "Say OK.", provider="gemini").lower()


def test_cli_budget_counts_uncached_calls_across_processes(monkeypatch):
    """claude_cli budget: only uncached calls count, the count lives in usage.csv, and the call after the budget is refused."""
    monkeypatch.setenv("LLM_MAX_CALLS", "2")
    n = {"k": 0}

    def cli(system, user, schema, t, model):
        n["k"] += 1
        return {"text": f"r{n['k']}"}, 1, 1
    monkeypatch.setitem(client.ADAPTERS, "claude_cli", (cli, None))
    assert client.generate("s", "a", provider="claude_cli") == "r1"
    assert client.generate("s", "a", provider="claude_cli") == "r1"          # cache hit: not counted
    assert client.cli_count() == 1
    client.set_run("again")                                                   # new process: count is read back from the file
    assert client.generate("s", "b", provider="claude_cli") == "r2"
    with pytest.raises(client.BudgetReached):
        client.generate("s", "c", provider="claude_cli")
    assert n["k"] == 2 and client.cli_count() == 2
    assert client.generate("s", "b", provider="claude_cli") == "r2"          # cached items still served after the budget is used up
    last = [r for r in client.USAGE.read_text().splitlines() if r.split(",")[-1]]
    assert last[-1].split(",")[-1] == "2"


def test_cli_limit_error_is_not_retried(monkeypatch):
    n = {"k": 0}

    def limited(system, user, schema, t, model):
        n["k"] += 1
        raise client.RateLimited()
    monkeypatch.setitem(client.ADAPTERS, "claude_cli", (limited, None))
    with pytest.raises(client.LimitReached):
        client.generate("s", "x", provider="claude_cli")
    assert n["k"] == 1 and client.cli_count() == 1                            # one attempt, counted, no retry loop
