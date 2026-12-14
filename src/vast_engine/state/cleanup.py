#!/usr/bin/env python3
# Apply durable recovery evidence before authorizing any failed-rental cleanup.
"""Resolve an interrupted startup without reconnecting or replaying a create."""

import sqlite3

from vast_engine.state.attempts import authorize
from vast_engine.state.bindings import VerifiedAccount
from vast_engine.state.cleanup_progress import advance_failure
from vast_engine.state.cleanup_state import cleanup_state
from vast_engine.state.completion import complete_rental
from vast_engine.state.deletion_types import TargetCheck
from vast_engine.state.readiness import readiness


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
    advance_failure(db, work, at)


def record_disappearance(
    db: sqlite3.Connection,
    proof: VerifiedAccount,
    target: TargetCheck,
    at: int,
) -> None:
    """Record absence on the exact original attempt before a record can disappear.

    Keep a stale row for later forget. A new incarnation of the native ID must
    never inherit the previous attempt's authority.
    """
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
        recover_rental(db, proof, op_id, at)
