#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_retry_notice_stderr.py
"""A retry notice goes to standard error or nowhere, and never fails the call."""

import subprocess
import sys
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[2] / "src"
CHILD = """
import sys
sys.path.insert(0, sys.argv[1])
from compute_ops.core.retry_reporting import RetryNotice, report_to_stderr
report_to_stderr(RetryNotice("list", 1, 3, 1.0, "rate limit", "slow down"))
"""
SHOWN = (
    b"retrying to list: attempt 1 of 3 hit a rate limit (slow down); "
    b"waiting 1s before trying again\n"
)


@pytest.mark.parametrize(
    ("redirect", "shown"),
    [("2>&-", b""), ("2>/dev/full", b""), ("", SHOWN)],
    ids=["closed", "full", "working"],
)
def test_a_retry_notice_is_shown_or_harmlessly_lost(
    redirect: str, shown: bytes
) -> None:
    shell = ["/bin/sh", "-c", f'exec "$@" {redirect}', "sh"]
    child = [sys.executable, "-I", "-B", "-c", CHILD, str(SOURCE)]
    done = subprocess.run([*shell, *child], capture_output=True, check=False)  # noqa: S603
    assert (done.returncode, done.stdout, done.stderr) == (0, b"", shown)
