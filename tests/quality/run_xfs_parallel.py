"""Run all offline tests on XFS with the reviewed two-worker schedule."""

import os
import shutil
import signal
import sys
from pathlib import Path
from time import monotonic
from typing import TYPE_CHECKING

from temp_storage import choices, workspace
from xfs_parallel_processes import UnsafeCleanupError, WorkerError
from xfs_parallel_schedule import execute
from xfs_parallel_worker import placement

if TYPE_CHECKING:
    from collections.abc import Sequence
    from types import FrameType


class CancelledError(RuntimeError):
    """The supervisor received an interrupt or termination signal."""


class Cancellation:
    """Defer interruption until any newly started process can be tracked."""

    signum: int | None = None

    def request(self, signum: int, _frame: FrameType | None) -> None:
        """Remember the signal."""
        self.signum = signum

    def check(self) -> None:
        """Raise after all started processes are tracked."""
        if self.signum is not None:
            raise CancelledError(signal.Signals(self.signum).name)


def run(cancellation: Cancellation) -> None:
    """Verify XFS and never remove a directory still owned by worker groups."""
    if Path.cwd().resolve() != Path(__file__).resolve().parents[2]:
        message = "Run the XFS parallel diagnostic from the checkout root"
        raise ValueError(message)
    if os.environ.get("PYTEST_ADDOPTS") or os.environ.get("PYTEST_PLUGINS"):
        message = "Unset PYTEST_ADDOPTS and PYTEST_PLUGINS for the XFS diagnostic"
        raise ValueError(message)
    with workspace(choices(os.environ, persistent=True), persistent=True) as selected:
        base = selected[0]
        expected = placement(base.parent)
        root = base.parent.with_name(base.parent.name + "-parallel")
        root.mkdir(mode=0o700)
        _schedule(root, expected, cancellation)


def _schedule(
    root: Path, expected: tuple[int, int], cancellation: Cancellation
) -> None:
    try:
        execute(root, expected, cancellation.check)
        cancellation.check()
    except UnsafeCleanupError:
        sys.stderr.write(
            f"Retaining XFS workspace because cleanup was not verified: {root}\n"
        )
        raise
    except BaseException:
        shutil.rmtree(root)
        raise
    shutil.rmtree(root)


def main(args: Sequence[str]) -> int:
    """Run only the diagnostic; accept no selection overrides."""
    if args:
        sys.stderr.write("Usage: run_xfs_parallel.py (no arguments)\n")
        return 2
    cancellation = Cancellation()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, cancellation.request)
    try:
        started = monotonic()
        run(cancellation)
        sys.stderr.write(
            f"XFS parallel diagnostic wall: {monotonic() - started:.2f}s\n"
        )
    except CancelledError as error:
        sys.stderr.write(f"XFS parallel diagnostic interrupted: {error}\n")
        return 128 + (cancellation.signum or signal.SIGINT)
    except (OSError, ValueError, WorkerError, TypeError) as error:
        sys.stderr.write(f"Cannot run XFS parallel diagnostic: {error}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
