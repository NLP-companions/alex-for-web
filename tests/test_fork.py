"""aLex web is a fork of the analyser: these checks make sure the tests exercise THIS copy.

The analyser is often installed in the same Python environment (an editable install of `alex-booknlp-analyser`), and both packages are
called `alex`. If the tests imported the analyser's, every test would pass while testing the wrong code. `pyproject.toml` puts this
project's folder first on the path; these tests fail if that ever stops working.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import alex

ROOT = Path(__file__).resolve().parent.parent


def test_the_tests_import_this_copy():
    """`alex` comes from this project's folder, not from an installed analyser."""
    assert Path(alex.__file__).resolve().is_relative_to(ROOT / "alex"), f"the tests use {alex.__file__}, not this project's alex/"


def test_a_python_started_from_here_imports_this_copy():
    """A Python started in this folder (as some tests do, `test_robustness`) also finds this copy first."""
    out = subprocess.run([sys.executable, "-c", "import alex; print(alex.__file__)"], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    assert Path(out.stdout.strip()).resolve().is_relative_to(ROOT / "alex"), out.stdout
