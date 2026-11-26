"""Runs each script-style test file (listed in tests/conftest.py) as a subprocess; a non-zero exit fails the test and shows the script's output."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import ROOT, SCRIPT_TESTS


@pytest.mark.parametrize("script", SCRIPT_TESTS)
def test_script(script):
    env = dict(os.environ, PYTHONPATH=str(ROOT / "scripts"), PFA_AGENT_SEARCH="plain", PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run([sys.executable, str(ROOT / "tests" / script)], cwd=ROOT, env=env, capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, f"{script} exited {r.returncode}\n{r.stdout[-3000:]}\n{r.stderr[-3000:]}"
