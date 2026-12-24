#!/usr/bin/env python3
# Charge each possible deletion before dispatch, including tries lost to a crash.
"""Attempt accounting under the caller's writer lock and short SQL transaction."""

from typing import TYPE_CHECKING

from compute_ops.core.state.attempts import authorize
from compute_ops.core.state.cleanup_gate import require_order
from compute_ops.core.state.cleanup_progress import advance_cleanup
from compute_ops.core.state.delete_evidence import Debit
from compute_ops.core.state.deletions import Deletion, deletion
from compute_ops.core.state.recovery_delete import require_session
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import stamp
from compute_ops.core.state.unlisted_sends import acknowledged, admit_dispatch
from compute_ops.core.state.values import checked_integer

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.deletion_types import TargetCheck
    from compute_ops.core.state.operation_ids import Coverage
    from compute_ops.providers.base.verified_account import VerifiedAccount


def authorized_delete(
    db: sqlite3.Connection,
    proof: VerifiedAccount,
    delete_id: str,
) -> Deletion:
    """Reject historical or uncommitted authority, even with tries left."""
    intent = deletion(db, delete_id)
    authorize(db, proof, intent.identity.provider)
    current = stamp(db)
    if (
        current.installation_id != intent.issued.installation_id
        or current.revision <= intent.issued.revision
    ):
        message = "No committed, active deletion for this installation"
        raise StateError(message)
    return intent


def charge_try(
    scope: Coverage,
    proof: VerifiedAccount,
    expected: Deletion,
    check: TargetCheck,
    at: int,
) -> Debit:
    """Debit exactly one try; only the original caller may send after commit."""
    db = scope.db
    scope.require(expected.op_id)
    intent = authorized_delete(db, proof, expected.delete_id)
    intent.require_pending()
    intent.check_target(check)
    admit_dispatch(db, intent, check, at)
    if intent != expected or intent.in_flight or intent.remaining <= 0:
        message = "Stale or exhausted budget; reconcile interrupted work first"
        raise StateError(message)
    require_session(scope, intent, check)
    require_order(db, intent, check)
    debit = Debit(intent.delete_id, intent.spent + 1)
    db.execute(
        "INSERT INTO delete_try "
        "(delete_id, ordinal, charged_at, charged_revision, outcome) "
        "SELECT ?, ?, ?, revision, 'in_flight' FROM installation",
        (debit.delete_id, debit.ordinal, checked_integer(at)),
    )
    db.execute(
        "UPDATE deletion SET changed_at = ? WHERE delete_id = ?",
        (at, intent.delete_id),
    )
    db.execute(
        "UPDATE operation SET changed_at = ? WHERE op_id = ?",
        (at, intent.op_id),
    )
    return debit


def finish_failed_try(db: sqlite3.Connection, intent: Deletion, at: int) -> None:
    """End explicit work on exhaustion, without clearing the exposure marker."""
    exhausted = intent.remaining == 0 or acknowledged(db, intent.delete_id)
    db.execute(
        "UPDATE deletion SET outcome = ?, changed_at = ? WHERE delete_id = ?",
        ("exhausted" if exhausted else "pending", at, intent.delete_id),
    )
    if exhausted:
        advance_cleanup(db, intent.op_id, at)
        db.execute(
            "UPDATE operation SET disposition = 'failed', changed_at = ?, "
            "ended_at = ? WHERE op_id = ? AND purpose = 'destruction'",
            (at, at, intent.op_id),
        )
