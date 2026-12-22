#!/usr/bin/env python3
# Persist or re-validate the retained target chosen by an explicit decision.
"""Only an unresolved creation or an incomplete restored instance may be retained."""

from typing import TYPE_CHECKING

from compute_ops.core.state import resources
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.confirmation_store import persist_result
from compute_ops.core.state.readiness import readiness
from compute_ops.core.state.recovery_checks import readiness_gaps
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import stamp
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.attempts import Attempt

CONFLICT = "Another record or unresolved attempt contradicts this target"
ORDINARY = "An ordinary unresolved or interrupted rental owns this; resolve it first"
REDUNDANT = "Resource already recorded; nothing here needs adopting or retaining"


def incomplete_gaps(
    db: sqlite3.Connection, prior: resources.Resource, target: resources.Target
) -> tuple[str, ...]:
    """Name what a restored, confirmed, unretained instance never finished.

    Refuses a record that differs from the live target, one owned by an ordinary
    rental of this installation, and anything already complete or retained.
    """
    if prior.target != target or prior.attempt_id is None:
        raise StateError(CONFLICT if prior.attempt_id else REDUNDANT)
    row = db.execute(
        "SELECT a.status, a.gone_at, o.origin_installation, r.retained_at, "
        "r.cleanup_policy FROM attempt a JOIN operation o USING (op_id) "
        "JOIN rental r USING (op_id) WHERE a.attempt_id = ?",
        (prior.attempt_id,),
    ).fetchone()
    if row is None or row[2] == stamp(db).installation_id:
        raise StateError(ORDINARY)
    if (row[0], row[1], row[3], row[4]) != ("confirmed", None, None, "retired"):
        raise StateError(REDUNDANT)
    gaps = readiness_gaps(db, prior.attempt_id)
    if not gaps:
        raise StateError(REDUNDANT)
    return gaps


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
