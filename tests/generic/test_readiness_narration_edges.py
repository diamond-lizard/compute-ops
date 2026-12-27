#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_readiness_narration_edges.py
"""Narration never fails a rental, and words the odd reports plainly."""

import errno
import subprocess
import sys
from pathlib import Path

from fake_ssh import ScriptedSsh, ready, refused
from fake_terminal import FakeTerminal
from fake_waiting import FakeClock
from readiness_support import access_to, account_states, narrated
from unheeded_support import unheeded

from compute_ops.providers.vast.narration import Narration
from compute_ops.providers.vast.readiness import BOOTING, wait_until_ready

SOURCE = Path(__file__).resolve().parents[2] / "src"
CHILD = """
import sys
sys.path.insert(0, sys.argv[1])
from compute_ops.core.progress import waiting_progress
from compute_ops.core.progress_preference import ProgressPreference
from compute_ops.core.waiting import Waiting
from compute_ops.providers.vast.narration import Narration
assert sys.stderr is None
story, waiting = Narration(), Waiting(60.0, 10.0)
story.begin("4242", waiting)
story.report(waiting, "loading", "pulling")
with waiting_progress("leaving", ProgressPreference(), 1.0) as advance:
    advance(1.0)
print("went on")
"""


class Gone(FakeTerminal):
    """A terminal which has hung up: every write fails."""

    def write(self, text: str) -> int:
        """Fail as a write to a vanished terminal does."""
        raise OSError(errno.EIO, f"cannot write {len(text)} characters")


def test_a_closed_standard_error_stops_neither_narration_nor_progress() -> None:
    shell = ["/bin/sh", "-c", 'exec "$@" 2>&-', "sh"]
    child = [sys.executable, "-I", "-B", "-c", CHILD, str(SOURCE)]
    done = subprocess.run([*shell, *child], capture_output=True, check=False)  # noqa: S603
    assert (done.returncode, done.stdout, done.stderr) == (0, b"went on\n", b"")


def test_a_line_which_cannot_be_written_is_dropped() -> None:
    story, waiting = Narration(), narrated(FakeClock(), Gone(), 60.0)
    story.begin("4242", waiting)
    story.report(waiting, "loading", "pulling")
    assert story.state == ("loading", "pulling")


def test_no_state_is_said_so_and_the_limit_is_rounded_up() -> None:
    story, terminal = Narration(), FakeTerminal()
    waiting = narrated(FakeClock(), terminal, 1199.9999)
    story.begin("4242", waiting)
    story.report(waiting, "", "")
    assert terminal.getvalue() == "[00:00 / 20:00] no state yet\n"


def test_a_refusal_before_running_is_narrated_as_starting() -> None:
    clock, terminal = FakeClock(), FakeTerminal()
    wait_until_ready(
        account_states("creating", "running"),
        access_to(ScriptedSsh([refused(), ready()])),
        narrated(clock, terminal, 60.0),
        unheeded,
    )
    assert f"[00:00 / 01:00] {BOOTING}" in terminal.getvalue().splitlines()
    assert clock.slept == [10.0]
