#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_cleanup_full_stdout.py
"""A full or closed standard output must neither stop a bar nor change the status."""

import os
import pty
import subprocess
import sys
import termios
from contextlib import suppress
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from collections.abc import Callable

# A child owns its streams, so nothing in this process has to be replaced.
CHILD = """
import os, sys
from compute_ops.core.progress import waiting_progress
from compute_ops.core.progress_preference import ProgressPreference
print("unflushed")
with waiting_progress("bar-behind-a-full-disk", ProgressPreference(), 5) as advance:
    advance(1)
sys.stderr.write("body-finished")
sys.stderr.flush()
os._exit(0)
"""


def test_a_full_standard_output_does_not_stop_a_bar_on_the_terminal() -> None:
    master, slave = pty.openpty()
    termios.tcsetwinsize(slave, (24, 80))
    with open("/dev/full", "w", encoding="utf-8") as full:  # noqa: PTH123
        done = subprocess.run(  # noqa: S603 - this interpreter, on fixed text
            [sys.executable, "-c", CHILD], stdout=full, stderr=slave, check=False
        )
    os.close(slave)
    shown = bytearray()
    with suppress(OSError):  # the terminal reports the closed end as an error
        while chunk := os.read(master, 4096):
            shown += chunk
    os.close(master)
    assert done.returncode == 0, shown.decode()
    assert b"bar-behind-a-full-disk" in shown
    assert b"body-finished" in shown


# The status is what click exits with, after the interpreter has flushed.
RESULT = """
import click
from compute_ops.cli.rent_outcome import emit
report = lambda: emit("Rented instance vast:4242: ready")
click.Command("rent", callback=report).main([])
"""


def full_disk() -> int:
    """Open a standard output which cannot take a byte."""
    return os.open("/dev/full", os.O_WRONLY)


def closed_pipe() -> int:
    """Open a pipe nobody will ever read."""
    reader, writer = os.pipe()
    os.close(reader)
    return writer


@pytest.mark.parametrize("output", [full_disk, closed_pipe])
def test_a_refused_result_is_said_on_stderr_and_exits_one(
    output: Callable[[], int],
) -> None:
    refused = output()
    done = subprocess.run(  # noqa: S603 - this interpreter, on fixed text
        [sys.executable, "-c", RESULT],
        stdout=refused,
        stderr=subprocess.PIPE,
        check=False,
    )
    os.close(refused)
    assert done.returncode == 1, done.stderr.decode()
    assert b"Rented instance vast:4242: ready" in done.stderr
