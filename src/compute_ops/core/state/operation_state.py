#!/usr/bin/env python3
# Read bounded operation evidence before taking or retiring a liveness object.
"""Terminal state alone cannot exclude later linked cleanup."""

from typing import TYPE_CHECKING

from compute_ops.core.state.attempts import authorize
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import Stamp, stamp

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.providers.base.verified_account import VerifiedAccount

# Own, unretained rentals only; a failed one qualifies for its unresolved attempt.
_ORIGINAL = (
    "SELECT o.op_id, o.provider FROM operation o JOIN rental r USING (op_id) "
    "JOIN installation i ON o.origin_installation = i.installation_id "
    "WHERE r.retained_at IS NULL AND r.cleanup_policy <> 'retired' "
    "AND o.disposition IN ('open', 'unresolved', 'failed') "
    "AND (?1 IS NULL OR o.op_id = ?1) AND ("
    "(r.cleanup_policy IN ('eligible', 'required') AND o.ended_at IS NULL) "
    "OR EXISTS (SELECT 1 FROM attempt a WHERE a.op_id = o.op_id "
    "AND a.status IN ('unconfirmed', 'unclear'))) "
    "ORDER BY o.started_at, o.op_id"
)


def rental_work(
    db: sqlite3.Connection, op_id: str | None = None
) -> tuple[tuple[str, str], ...]:
    """List (operation, provider) of original rentals a later rent rechecks."""
    if pending_recovery(db) is not None:
        return ()
    return tuple((row[0], row[1]) for row in db.execute(_ORIGINAL, (op_id,)))


def released_keys(db: sqlite3.Connection) -> tuple[tuple[str, str, str], ...]:
    """List every released (provider, kind, label), for late-arrival reports only."""
    if pending_recovery(db) is not None:
        return ()
    rows = db.execute(
        "SELECT provider, kind, label FROM attempt_release "
        "ORDER BY released_at DESC, provider, label"
    )
    return tuple((row[0], row[1], row[2]) for row in rows)


def check_stamp(db: sqlite3.Connection, expected: Stamp) -> None:
    """Invalidate a stale preflight before creating any operation object."""
    if stamp(db) != expected:
        message = "Stale operation decision; refresh state"
        raise StateError(message)


def unfinished(db: sqlite3.Connection, op_id: str, proof: VerifiedAccount) -> bool:
    """Identify running or resumable work, never restored or archived authority."""
    row = db.execute(
        "SELECT provider, disposition, ended_at FROM operation "
        "JOIN installation ON origin_installation = installation_id WHERE op_id = ?",
        (op_id,),
    ).fetchone()
    if row is None:
        message = "No operation in the current installation"
        raise StateError(message)
    authorize(db, proof, row[0])
    return row[1] in ("open", "unresolved") and row[2] is None


def require_resumable(
    db: sqlite3.Connection,
    op_id: str,
    proof: VerifiedAccount,
) -> None:
    """Require unfinished work, or a failed rental's own unresolved attempt."""
    if not unfinished(db, op_id, proof) and not rental_work(db, op_id):
        message = "Operation is no longer unfinished"
        raise StateError(message)


def require_obsolete(db: sqlite3.Connection, op_id: str) -> None:
    """Require no reusable authority, including after failed instance deletion."""
    row = db.execute(
        "SELECT 1 FROM operation o WHERE op_id = ?1 AND (ended_at IS NULL "
        "OR disposition IN ('open', 'unresolved') OR EXISTS ("
        "SELECT 1 FROM rental WHERE op_id = ?1 AND ("
        "cleanup_policy IN ('required', 'eligible') OR retry_attempt_id IS NOT NULL "
        "OR volume_cleanup IN ('conditional', 'required'))) OR EXISTS ("
        "SELECT 1 FROM attempt WHERE op_id = ?1 "
        "AND status IN ('unclear','unconfirmed')) "
        "OR EXISTS (SELECT 1 FROM deletion WHERE op_id = ?1 AND outcome = 'pending' "
        "AND retired_at IS NULL AND resolved_at IS NULL))",
        (op_id,),
    ).fetchone()
    if row is not None:
        message = "Operation still has possible work"
        raise StateError(message)
