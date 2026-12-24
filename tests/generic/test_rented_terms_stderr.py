#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rented_terms_stderr.py
"""A warning reaches standard error; one that cannot never fails the process."""

import subprocess
import sys
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[2] / "src"
CHILD = """
import sys
sys.path.insert(0, sys.argv[1])
from compute_ops.core.terms_check import warn_on_stderr
warn_on_stderr("a difference")
"""


@pytest.mark.parametrize(
    ("redirect", "shown"),
    [("2>&-", b""), ("2>/dev/full", b""), ("", b"a difference\n")],
    ids=["closed", "full", "working"],
)
def test_a_warning_is_shown_or_harmlessly_lost(redirect: str, shown: bytes) -> None:
    shell = ["/bin/sh", "-c", f'exec "$@" {redirect}', "sh"]
    child = [sys.executable, "-I", "-B", "-c", CHILD, str(SOURCE)]
    done = subprocess.run([*shell, *child], capture_output=True, check=False)  # noqa: S603
    assert (done.returncode, done.stdout, done.stderr) == (0, b"", shown)
