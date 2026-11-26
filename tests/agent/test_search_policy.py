"""search_policy: HyDE by default, plain on request, and a plain fallback when the HyDE call fails. No LLM call is made here."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "agent"))
sys.path.insert(0, str(ROOT / "scripts" / "retrieval"))
import tools
import query_rewrite


def test_plain_search_makes_no_llm_call(monkeypatch):
    monkeypatch.setattr(query_rewrite, "run_method", lambda *a, **k: (_ for _ in ()).throw(AssertionError("HyDE must not run")))
    r = tools.search_policy("care_classic", "room rent limit", method="plain")
    assert r["search"] == "plain" and 1 <= len(r["passages"]) <= 5
    assert all(p["chunk_id"].startswith("care_classic:") for p in r["passages"])


def test_hyde_is_used_when_asked(monkeypatch):
    seen = {}
    plain = tools.search_policy("care_classic", "room rent limit", method="plain")["passages"]
    def fake(method, question, policy, k=10, rewrites=None):
        seen.update(method=method, question=question, policy=policy, k=k)
        return [p["chunk_id"] for p in plain][::-1]
    monkeypatch.setattr(query_rewrite, "run_method", fake)
    r = tools.search_policy("care_classic", "room rent limit", method="hyde")
    assert seen == dict(method="m3", question="room rent limit", policy="care_classic", k=5)
    assert r["search"] == "hyde" and [p["chunk_id"] for p in r["passages"]] == [p["chunk_id"] for p in plain][::-1]


def test_hyde_failure_falls_back_to_plain(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("provider down")
    monkeypatch.setattr(query_rewrite, "run_method", boom)
    r = tools.search_policy("niva_aspire", "maternity waiting period", method="hyde")
    assert r["search"].startswith("plain (HyDE unavailable") and r["passages"]


def test_default_is_hyde_outside_tests():
    import subprocess, os
    env = {k: v for k, v in os.environ.items() if k != "PFA_AGENT_SEARCH"}
    env["PYTHONPATH"] = str(ROOT / "scripts")
    out = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0,'scripts/agent'); import tools; print(tools.SEARCH_METHOD)"],
                         cwd=ROOT, env=env, capture_output=True, text=True)
    assert out.stdout.strip() == "hyde", out.stderr
