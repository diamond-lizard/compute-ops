#!/usr/bin/env python3
# Reacquire the writer after an operator answers an attempt settlement prompt.
"""Only this acquisition may wait. A timeout leaves the attempt unsettled."""

import math
from contextlib import ExitStack, contextmanager
from typing import TYPE_CHECKING

from compute_ops.core.state.locks import WriterBusyError, WriterLock, writer

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from compute_ops.core.waiting import Waiting


def _acquire(stack: ExitStack, root: Path, waiting: Waiting) -> WriterLock:
    """Retry only contention against one deadline, never after oversleeping."""
    for seconds in (waiting.timeout_seconds, waiting.interval_seconds):
        if not math.isfinite(seconds) or seconds <= 0:
            message = "Settlement timeout and polling interval must be positive"
            raise ValueError(message)
    deadline = waiting.clock() + waiting.timeout_seconds
    while waiting.clock() < deadline:
        try:
            owner = stack.enter_context(writer(root))
        except WriterBusyError:
            _pause(waiting, deadline)
            continue
        if waiting.clock() < deadline:
            return owner
        break
    message = f"State directory {root} is busy; retry attempt settlement"
    raise WriterBusyError(message)


def _pause(waiting: Waiting, deadline: float) -> None:
    """Limit the last sleep to the remaining part of the settlement window."""
    remaining = deadline - waiting.clock()
    if remaining > 0:
        waiting.sleep(min(remaining, waiting.interval_seconds))


@contextmanager
def settlement_writer(root: Path, waiting: Waiting) -> Iterator[WriterLock]:
    """Hold W for fresh revalidation and settlement, never retrying the body."""
    with ExitStack() as stack:
        yield _acquire(stack, root, waiting)
