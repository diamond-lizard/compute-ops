#!/usr/bin/env python3
# Look an original unclear create up by its exact label within a bounded wait.
"""A negative, an inconclusive read and a unique exact match stay distinct."""

from math import isfinite
from typing import TYPE_CHECKING

from compute_ops.core.candidate_evidence import CandidateStands
from compute_ops.core.original_observation import observe_original
from compute_ops.core.pacing import remaining_delay
from compute_ops.core.progress import waiting_progress
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
    Unlabelled,
)

if TYPE_CHECKING:
    from compute_ops.core.original_observation import AttemptLookup, Undecided
    from compute_ops.core.progress import Advance
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.state.resources import Target
    from compute_ops.core.waiting import Waiting

type Waited = Target | CompleteNegative | Undecided | None


def require_bounds(waiting: Waiting) -> None:
    """Refuse a wait that could never look or never end, before anything is sent."""
    bounds = (waiting.timeout_seconds, waiting.interval_seconds)
    if not all(isfinite(value) and value > 0 for value in bounds):
        message = "A bounded wait needs a finite positive timeout and interval"
        raise ValueError(message)


def _weight(seen: Undecided) -> int:
    """Rank how much an undecided answer says about what stands in the way."""
    if isinstance(seen, Unlabelled):
        return 2
    if isinstance(seen, CandidateStands):
        return 1 if seen.unread else 2
    return 0


def _keep(held: Undecided | None, found: Undecided) -> Undecided:
    """Prefer an answer that names what stands in the way over a bare failure."""
    if held is None:
        return found
    weight = _weight(found)
    return found if weight and weight >= _weight(held) else held


def _poll(
    attempt: Attempt, lookup: AttemptLookup, waiting: Waiting, bar: Advance
) -> Waited:
    """Probe at the interval to one cutoff; an answer at or after it is late."""
    worst: Undecided | None = None
    negative, last = False, None
    deadline = (reported := waiting.clock()) + waiting.timeout_seconds
    while (now := waiting.clock()) < deadline:
        pause = min(
            remaining_delay(last, now, waiting.interval_seconds), deadline - now
        )
        if pause > 0:
            waiting.sleep(pause)
        if (last := waiting.clock()) >= deadline:
            break
        found = observe_original(attempt, lookup)
        if (now := waiting.clock()) >= deadline:
            worst = worst or Inconclusive.FAILED_READ
            break
        if isinstance(found, ExactMatch):
            return found.value
        if isinstance(found, CompleteNegative):
            negative = True
        else:
            worst = _keep(worst, found)
        bar(now - reported)
        reported = now
    return worst or (CompleteNegative() if negative else None)


def wait_for_original(
    attempt: Attempt, lookup: AttemptLookup, waiting: Waiting
) -> Waited:
    """Return the one exact target, or what an unsuccessful wait actually saw.

    Any undecided or late read taints the wait; None means nothing was read.
    """
    label = f"waiting for {attempt.label}"
    with waiting_progress(label, waiting.progress, waiting.timeout_seconds) as bar:
        return _poll(attempt, lookup, waiting, bar)
