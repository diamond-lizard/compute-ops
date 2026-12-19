"""Verify failing XFS workers stop their sibling, without relying on mocks."""

import os
import sys
from time import monotonic
from typing import TYPE_CHECKING

import pytest
from xfs_parallel_processes import WorkerError, supervise

if TYPE_CHECKING:
    from pathlib import Path

_WAIT = """
import os, signal, sys
from pathlib import Path
ready = Path(sys.argv[1])
private = ready.with_suffix('.pending')
private.write_text(str(os.getpid()), encoding='ascii')
private.replace(ready)
signal.pause()
"""
_FAIL = """
import sys, time
from pathlib import Path
ready = Path(sys.argv[1])
end = time.monotonic() + 5
while not ready.exists() and time.monotonic() < end:
    time.sleep(0.01)
sys.exit(17 if ready.exists() else 18)
"""


def _active() -> None:
    pass


def test_failure_of_one_lane_reaps_the_other(tmp_path: Path) -> None:
    ready = tmp_path / "worker.pid"
    commands = [
        [sys.executable, "-c", _WAIT, str(ready)],
        [sys.executable, "-c", _FAIL, str(ready)],
    ]
    with pytest.raises(WorkerError, match="exited 17;"):
        supervise(commands, _active)
    pid = int(ready.read_text(encoding="ascii"))
    with pytest.raises(ProcessLookupError):
        os.killpg(pid, 0)


def test_cancellation_reaps_the_worker(tmp_path: Path) -> None:
    ready = tmp_path / "worker.pid"

    deadline = monotonic() + 5

    def check_active() -> None:
        if monotonic() >= deadline:
            message = "worker never became ready"
            raise TimeoutError(message)
        if ready.exists():
            message = "cancelled"
            raise InterruptedError(message)

    with pytest.raises(InterruptedError, match="cancelled"):
        supervise([[sys.executable, "-c", _WAIT, str(ready)]], check_active)
    with pytest.raises(ProcessLookupError):
        os.killpg(int(ready.read_text(encoding="ascii")), 0)
