#!/usr/bin/env python3
# Run ./tests/quality/run_tests.py routine, persistent or model from the root.
"""Use the same offline tests and SQLite settings on both storage paths."""

import os
import signal
import sys
from typing import TYPE_CHECKING, Final

import pytest
from temp_storage import choices, workspace

if TYPE_CHECKING:
    from collections.abc import Sequence
    from types import FrameType

USAGE: Final = """Usage: ./tests/quality/run_tests.py {routine|persistent|model}
  routine     Prefer tmpfs, otherwise use the normal pytest temporary location.
  persistent  Require a recognized local disk filesystem for storage acceptance.
  model       Run only the random lifecycle sequences, on storage as for routine.
Override the parent with COMPUTE_OPS_TEST_TMPDIR or COMPUTE_OPS_PERSISTENT_TMPDIR.
"""
# pytest collects these only when named: no other run includes them.
MODEL: Final = tuple(
    f"tests/model/model_{name}.py"
    for name in (
        "sequences",
        "walks",
        "deletion_walks",
        "refusal_walks",
        "adoption_walks",
        "detections",
    )
)


def _interrupt(_signal: int, _frame: FrameType | None) -> None:
    """Unwind the workspace context on termination as well as keyboard interrupt."""
    raise KeyboardInterrupt


def run(mode: str) -> int:
    """Report the selected filesystem and give pytest only an unused private child."""
    persistent = mode == "persistent"
    selected = MODEL if mode == "model" else ("tests",)
    candidates = choices(os.environ, persistent=persistent)
    with workspace(candidates, persistent=persistent) as (base, storage, reason):
        sys.stderr.write(f"pytest storage: {mode}, {storage.kind} ({reason})\n")
        status = pytest.main([*selected, "-m", "not live", "--basetemp", str(base)])
    return 1 if status == pytest.ExitCode.INTERRUPTED else int(status)


def main(args: Sequence[str]) -> int:
    """Validate a single mode and return the exit status of its tests."""
    if len(args) == 1 and args[0] == "--help":
        sys.stderr.write(USAGE)
        return 0
    if len(args) != 1 or args[0] not in {"routine", "persistent", "model"}:
        sys.stderr.write("Expected one mode.\n" + USAGE)
        return 2
    try:
        return run(args[0])
    except (OSError, ValueError) as error:
        sys.stderr.write(f"Cannot run tests: {error}\n")
        return 1
    except KeyboardInterrupt:
        return 1


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, _interrupt)
    sys.exit(main(sys.argv[1:]))
