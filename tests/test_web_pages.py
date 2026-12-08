"""Web page checks run with the Python tests: every inline script compiles and the web unit tests pass.

A missing ")" on /data (8 Dec 2026) left the page blank while the data feed was healthy.
"""
import shutil
import subprocess
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parent.parent / "web"
TESTS = sorted(WEB.glob("*.test.mjs"))


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
@pytest.mark.parametrize("test", TESTS, ids=[t.name for t in TESTS])
def test_web_js(test):
    out = subprocess.run(["node", str(test)], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stdout + out.stderr
