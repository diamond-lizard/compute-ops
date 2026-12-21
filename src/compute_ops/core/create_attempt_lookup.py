#!/usr/bin/env python3
# Look an original unclear create up by its exact label within a bounded wait.
"""A negative, an inconclusive read and a unique exact match stay distinct."""

from math import isfinite
from typing import TYPE_CHECKING

from compute_ops.core.pacing import remaining_delay
from compute_ops.core.progress import waiting_progress
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
)
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from compute_ops.core.create_attempt_types import AttemptLookup
    from compute_ops.core.progress import Advance
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.state.resources import Target
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.base.provider_observation import LookupResult

type Waited = Target | CompleteNegative | Inconclusive | None


def require_bounds(waiting: Waiting) -> None:
    """Refuse a wait that could never look or never end, before anything is sent."""
    bounds = (waiting.timeout_seconds, waiting.interval_seconds)
    if not all(isfinite(value) and value > 0 for value in bounds):
        message = "A bounded wait needs a finite positive timeout and interval"
        raise ValueError(message)


def _is_original(attempt: Attempt, target: Target) -> bool:
    """Require the exact provider, kind, full label and any earlier candidate ID."""
    return (
        target.identity.provider == attempt.provider
        and target.kind is attempt.quote.kind
        and target.label == attempt.label
        and attempt.candidate_id in (None, target.identity.native_id)
    )


def observe_original(attempt: Attempt, lookup: AttemptLookup) -> LookupResult[Target]:
    """Read once; a match for anything but this attempt proves nothing."""
    try:
        found = lookup.observe(attempt.quote.kind, attempt.label)
    except ProviderCallError:
        return Inconclusive.FAILED_READ
    if isinstance(found, ExactMatch) and not _is_original(attempt, found.value):
        return Inconclusive.AMBIGUOUS_MATCH
    return found


def _poll(
    attempt: Attempt, lookup: AttemptLookup, waiting: Waiting, bar: Advance
) -> Waited:
    """Probe at the interval to one cutoff; an answer at or after it is late."""
    worst: Inconclusive | None = None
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
        worst = worst or (found if isinstance(found, Inconclusive) else None)
        negative = negative or isinstance(found, CompleteNegative)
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
