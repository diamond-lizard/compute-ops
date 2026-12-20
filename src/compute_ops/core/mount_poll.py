#!/usr/bin/env python3
# Poll to a deadline without overshoot; imported by mount waits, never run.
"""Polling for something observable, never past the time allowed for it.

The whole budget is used and no more: the last wait is cut to what remains,
and nothing probes at, or accepts an answer from, the deadline or later.
"""

from typing import TYPE_CHECKING

from compute_ops.core.pacing import remaining_delay

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.progress import Advance
    from compute_ops.core.waiting import Waiting


def poll_to_deadline[T](
    probe: Callable[[], T | None],
    waiting: Waiting,
    advance: Advance,
) -> T | None:
    """Return the first answer the probe gives in time, or None at the deadline."""
    started = waiting.clock()
    deadline = started + waiting.timeout_seconds
    last_probe: float | None = None
    reported = started
    while (now := waiting.clock()) < deadline:
        delay = remaining_delay(last_probe, now, waiting.interval_seconds)
        pause = min(delay, deadline - now)
        if pause > 0:
            waiting.sleep(pause)
        last_probe = waiting.clock()
        if last_probe >= deadline:
            break
        answer = probe()
        finished = waiting.clock()
        if finished >= deadline:
            break
        if answer is not None:
            return answer
        advance(finished - reported)
        reported = finished
    return None
