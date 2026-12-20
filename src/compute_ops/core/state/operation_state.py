#!/usr/bin/env python3
# Read bounded operation evidence before taking or retiring a liveness object.
"""Terminal state alone cannot exclude later linked cleanup."""

from typing import TYPE_CHECKING

from compute_ops.core.state.attempts import authorize
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import Stamp, stamp

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.providers.base.verified_account import VerifiedAccount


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
    """Require unfinished work for reconciliation without authorising replay."""
    if not unfinished(db, op_id, proof):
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
