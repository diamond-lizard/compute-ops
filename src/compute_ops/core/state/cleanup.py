#!/usr/bin/env python3
# Apply durable recovery evidence before authorizing any failed-rental cleanup.
"""Resolve an interrupted startup without reconnecting or replaying a create."""

from typing import TYPE_CHECKING

from compute_ops.core.state.attempts import authorize
from compute_ops.core.state.cleanup_progress import advance_failure
from compute_ops.core.state.cleanup_state import cleanup_state
from compute_ops.core.state.completion import complete_rental
from compute_ops.core.state.readiness import Readiness, readiness
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.deletion_types import TargetCheck
    from compute_ops.core.state.operation_ids import Coverage
    from compute_ops.providers.base.verified_account import VerifiedAccount


def key_unchecked(db: sqlite3.Connection, facts: Readiness) -> bool:
    """Say whether settling the pending bootstrap pin could prove startup success."""
    if facts.ssh_at is None or facts.volume is not None:
        return False
    pending = db.execute(
        "SELECT 1 FROM pin_write WHERE attempt_id = ? AND source = 'bootstrap'",
        (facts.attempt_id,),
    ).fetchone()
    return pending is not None


def _check_bootstrap(db: sqlite3.Connection, facts: Readiness) -> None:
    """Keep the SSH stage open if settling its file could prove startup success."""
    if key_unchecked(db, facts):
        message = "Inspect and settle the pending bootstrap pin before rental recovery"
        raise StateError(message)


def recover_rental(
    db: sqlite3.Connection,
    proof: VerifiedAccount,
    op_id: str,
    at: int,
) -> None:
    """Handle failure or verified interruption after the caller checks liveness.

    Already proven readiness wins over cleanup. Unidentified resources need a
    lookup, not an inferred ID. Never create the missing half of a rental.
    """
    work = cleanup_state(db, op_id)
    authorize(db, proof, work.provider)
    if work.policy == "settled":
        return
    if work.instance and work.instance.identity:
        facts = readiness(db, work.instance.attempt_id)
        if facts.ready:
            complete_rental(db, proof, facts.attempt_id, at)
            return
        if not work.instance.gone:
            _check_bootstrap(db, facts)
    advance_failure(db, work, at)


def record_disappearance(
    scope: Coverage,
    proof: VerifiedAccount,
    target: TargetCheck,
    at: int,
) -> None:
    """Record absence on the exact original attempt before a record can disappear.

    Keep a stale row for later forget. A new incarnation of the native ID must
    never inherit the previous attempt's authority.
    """
    db = scope.db
    row = db.execute(
        "SELECT a.op_id, a.attempt_id, r.cleanup_policy FROM resource s "
        "JOIN attempt a USING (attempt_id) JOIN rental r ON r.op_id = a.op_id "
        "WHERE s.provider = ? AND s.kind = ? AND s.native_id = ? AND a.gone_at IS NULL",
        target.key,
    ).fetchone()
    if row is None:
        return
    op_id, attempt_id, policy = row
    db.execute(
        "UPDATE attempt SET gone_at = ?, changed_at = ? WHERE attempt_id = ?",
        (at, at, attempt_id),
    )
    if policy in ("eligible", "required"):
        scope.require(op_id)
        recover_rental(db, proof, op_id, at)
