#!/usr/bin/env python3
# Build a pending attempt with a candidate and the reads that keep it standing.
"""State and writer are real; only the provider answers are scripted."""

from typing import TYPE_CHECKING

from operation_support import update
from settle_attempt_support import pending
from state_support import ACCOUNT

from compute_ops.core.state.attempts import mark_unclear
from compute_ops.core.state.locks import writer
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
)

if TYPE_CHECKING:
    from pathlib import Path

    from candidate_support import Held
    from state_fixtures import Bound

    from compute_ops.core.state.attempts import Attempt

NONE = CompleteNegative()
STANDING: list[Held] = [
    ExactMatch("other"),
    ExactMatch(None),
    Inconclusive.FAILED_READ,
    Inconclusive.INCOMPLETE_INVENTORY,
]


def with_candidate(parent: Path) -> tuple[Bound, Attempt]:
    """Publish a root holding one unclear instance attempt with candidate 77."""
    bound, attempt = pending(parent)
    with writer(bound.root) as owner, update(owner) as db:
        mark_unclear(db, ACCOUNT, attempt.attempt_id, 3, "77")
    return bound, attempt
