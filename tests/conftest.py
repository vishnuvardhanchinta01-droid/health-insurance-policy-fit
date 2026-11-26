"""Shared pytest setup: one command runs every test.
  .venv/bin/python -m pytest -q                  everything (about 10 minutes; tests/phase1 is the slow part)
  .venv/bin/python -m pytest -q -m "not slow"    everything except tests/phase1 (about 1 minute)
No test calls an LLM: the agent's search_policy runs the plain retrieval here (PFA_AGENT_SEARCH=plain), and tests/llm uses a fake provider
(its one live smoke test is skipped unless GEMINI_API_KEY is set).
Some older test files are plain scripts that print "x/y passed" and exit non-zero on failure; pytest does not import them
(collect_ignore below) and tests/test_scripts.py runs each one as a subprocess instead, so a failing script fails the run."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("PFA_AGENT_SEARCH", "plain")
sys.path.insert(0, str(ROOT / "scripts"))

SCRIPT_TESTS = [
    "agent/test_multiyear_tools.py",
    "cost/test_cis.py", "cost/test_citations.py", "cost/test_display.py", "cost/test_multiyear.py",
    "cost/test_oop.py", "cost/test_premium.py", "cost/test_validation.py",
    "index/test_passages.py", "index/test_xref_graph.py",
    "report/test_personas.py",
]
collect_ignore = SCRIPT_TESTS


def pytest_collection_modifyitems(config, items):
    import pytest
    for item in items:
        if "phase1" in Path(str(item.fspath)).parts:
            item.add_marker(pytest.mark.slow)
