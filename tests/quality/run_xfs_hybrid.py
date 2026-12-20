"""Run all offline tests on tmpfs, then the reviewed subset on XFS.

Diagnostic only, not storage acceptance. The Make target for this check runs
it from the checkout root without arguments.
"""

import os
import signal
import sys
from pathlib import Path
from time import monotonic
from typing import TYPE_CHECKING

from run_xfs_parallel import Cancellation, CancelledError
from xfs_hybrid_manifest import selectors
from xfs_hybrid_selection import derive, digest
from xfs_hybrid_stage import Outcome, stage
from xfs_parallel_processes import WorkerError

if TYPE_CHECKING:
    from collections.abc import Sequence

_ADDED = "tests/quality/test_xfs_hybrid_"
_BUDGET = 3600.0


class Budgeted(Cancellation):
    """Cancellation that also stops the run when a safety budget is spent."""

    deadline: float = float("inf")

    def check(self) -> None:
        """Raise on a signal or an exhausted budget, after children are tracked."""
        super().check()
        if monotonic() > self.deadline:
            message = f"XFS hybrid diagnostic exceeded its {_BUDGET:.0f}s budget"
            raise TimeoutError(message)


def _say(kind: str, outcome: Outcome, note: str) -> None:
    sys.stderr.write(
        f"XFS hybrid {kind}: {len(outcome.ids)} IDs{note}, "
        f"sha256 {digest(outcome.ids)}, all passed in {outcome.seconds:.2f}s\n"
    )


def run(limit: Budgeted) -> None:
    """Validate the full tmpfs run, derive the subset, then repeat it on XFS."""
    if Path.cwd().resolve() != Path(__file__).resolve().parents[2]:
        message = "Run the XFS hybrid diagnostic from the checkout root"
        raise ValueError(message)
    if os.environ.get("PYTEST_ADDOPTS") or os.environ.get("PYTEST_PLUGINS"):
        message = "Unset PYTEST_ADDOPTS and PYTEST_PLUGINS for the diagnostic"
        raise ValueError(message)
    chosen = selectors()
    started = monotonic()
    limit.deadline = started + _BUDGET
    full = stage("tmpfs", None, chosen, os.environ, limit.check)
    added = sum(node.startswith(_ADDED) for node in full.ids)
    _say("tmpfs", full, f" ({added} in {_ADDED}*)")
    subset = derive(full.ids, chosen)
    part = stage("xfs", subset, chosen, os.environ, limit.check)
    _say("xfs", part, f" of {len(chosen)} reviewed selectors")
    if {node: full.phases[node] for node in subset} != part.phases:
        message = "XFS phases differ from the matching tmpfs cases"
        raise ValueError(message)
    limit.check()
    sys.stderr.write(
        f"XFS hybrid diagnostic complete (diagnostic only, not acceptance): "
        f"tmpfs {len(full.ids)}, xfs {len(part.ids)}, "
        f"total {monotonic() - started:.2f}s\n"
    )


def main(args: Sequence[str]) -> int:
    """Run only the diagnostic; accept no selection overrides."""
    if args:
        sys.stderr.write("Usage: run_xfs_hybrid.py (no arguments)\n")
        return 2
    limit = Budgeted()
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP, signal.SIGQUIT):
        signal.signal(sig, limit.request)
    try:
        run(limit)
    except CancelledError as error:
        sys.stderr.write(f"XFS hybrid diagnostic interrupted: {error}\n")
        return 128 + (limit.signum or signal.SIGINT)
    except (OSError, ValueError, WorkerError, TypeError, KeyError) as error:
        sys.stderr.write(f"Cannot run XFS hybrid diagnostic: {error}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
