#!/usr/bin/env python3
# Persist or re-validate the retained target chosen by an explicit decision.
"""Only an unresolved creation or an incomplete restored instance may be retained."""

from typing import TYPE_CHECKING

from compute_ops.core.state import resources
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.confirmation_store import persist_result
from compute_ops.core.state.readiness import readiness
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.attempts import Attempt


def retain_match(
    db: sqlite3.Connection,
    attempt: Attempt,
    live: resources.Observation,
) -> resources.Resource:
    """Record a newly retained result or return the already retained instance."""
    target = live.target
    if attempt.status in (AttemptStatus.UNCONFIRMED, AttemptStatus.UNCLEAR):
        source = resources.Provenance.RESTORED
        return persist_result(db, attempt.attempt_id, live, source)
    prior = resources.recorded(db, target.identity, target.kind)
    if (
        attempt.status is not AttemptStatus.CONFIRMED
        or target.kind is not ResourceKind.INSTANCE
        or prior is None
        or prior.target != target
        or prior.attempt_id != attempt.attempt_id
        or readiness(db, attempt.attempt_id).ready
    ):
        message = "Only an incomplete restored instance may be retained again"
        raise StateError(message)
    return prior
