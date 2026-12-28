#!/usr/bin/env python3
# Imported by the rental adapter: look for an endpoint inside one budget.
"""Looks are paced and timed; what a late reply says is not acted on."""

from contextlib import contextmanager
from typing import TYPE_CHECKING

from compute_ops.core.pacing import remaining_delay
from compute_ops.core.readiness_deadlines import Deadline
from compute_ops.core.ssh_errors import InstanceNeverReadyError

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from compute_ops.core.last_report import LastReport
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.ssh_target import SshTarget


def _unjudged() -> None:
    """Judge nothing."""


@contextmanager
def reporting(last: Callable[[], LastReport]) -> Iterator[None]:
    """Give the error of a spent budget what the provider last said."""
    try:
        yield
    except InstanceNeverReadyError as error:
        error.said = last()
        raise


def _looked(
    look: Callable[[], SshTarget | None],
    deadline: Deadline,
    judged: Callable[[], None],
) -> SshTarget | None:
    """Look once and judge what it showed, unless the reply is late.

    A failing look, such as one which met a flawed endpoint, is judged first, so
    that a startup reported as failed is what ends the wait.
    """
    try:
        found = look()
    except Exception:
        if not deadline.expired():
            judged()
        raise
    if not deadline.expired():
        judged()
    return found


def wait_for_target(
    look: Callable[[], SshTarget | None],
    instance: ResourceId,
    waiting: Waiting,
    last: float | None = None,
    *,
    judged: Callable[[], None] = _unjudged,
) -> SshTarget:
    """Look, pace and look again until an endpoint shows or the budget is spent.

    No look starts at or after the deadline and a reply that lands after it is
    discarded, so a late endpoint is never returned. ``last`` is when a look was
    already made, so that the first one here is paced after it. ``judged`` is
    called after each look whose reply is not late, also a failing one, and ends
    the wait by raising.
    """
    deadline = Deadline(waiting.timeout_seconds, waiting.clock)
    while True:
        pause = remaining_delay(last, waiting.clock(), waiting.interval_seconds)
        pause = min(pause, deadline.remaining())
        if pause > 0:
            waiting.sleep(pause)
        if deadline.expired():
            break
        last = waiting.clock()
        found = _looked(look, deadline, judged)
        if deadline.expired():
            break
        if found is not None:
            return found
    detail = "the provider reported no endpoint before the deadline"
    raise InstanceNeverReadyError(instance, waiting.timeout_seconds, detail)
