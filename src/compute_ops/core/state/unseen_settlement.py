#!/usr/bin/env python3
# Imported by deletion settlement: an unseen instance is left only by forgetting.
"""Nothing a provider reports settles an instance which it has never shown."""

from typing import TYPE_CHECKING

from compute_ops.core.state.cleanup import record_disappearance
from compute_ops.core.state.delete_evidence import classify
from compute_ops.core.state.deletion_types import DeleteOutcome
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.unseen_instances import unseen_instance

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.delete_evidence import DeleteReport
    from compute_ops.core.state.deletion_types import TargetCheck
    from compute_ops.core.state.deletions import Deletion
    from compute_ops.core.state.operation_ids import Coverage
    from compute_ops.core.state.unseen_instances import UnseenInstance
    from compute_ops.providers.base.verified_account import VerifiedAccount


def require_forgotten(
    db: sqlite3.Connection, target: TargetCheck, outcome: DeleteOutcome
) -> UnseenInstance | None:
    """Return the unseen target, which only a forget may settle.

    A caller that gets here with anything else should have decided earlier.
    """
    unseen = unseen_instance(db, target.identity, target.kind)
    if unseen is not None and outcome is not DeleteOutcome.FORGOTTEN:
        message = f"The provider has never shown {unseen}; it stays pending"
        raise StateError(message)
    return unseen


def _abandon_cleanup(scope: Coverage, attempt_id: str, at: int) -> None:
    """End a forgotten instance's rental without recording anything as gone.

    Nothing is cleaned up automatically afterwards, its volume included.
    """
    db = scope.db
    op_id, policy = db.execute(
        "SELECT a.op_id, r.cleanup_policy FROM attempt a "
        "JOIN rental r ON r.op_id = a.op_id WHERE a.attempt_id = ?",
        (attempt_id,),
    ).fetchone()
    pending = policy in ("eligible", "required")
    if pending:
        scope.require(op_id)
    db.execute(
        "UPDATE rental SET cleanup_policy = CASE cleanup_policy WHEN 'retired' "
        "THEN 'retired' ELSE 'settled' END, volume_cleanup = CASE WHEN "
        "volume_cleanup IN ('conditional', 'required') THEN 'settled' "
        "ELSE volume_cleanup END, retry_attempt_id = NULL WHERE op_id = ?",
        (op_id,),
    )
    if pending:
        db.execute(
            "UPDATE operation SET stage = 'completion', disposition = 'failed', "
            "changed_at = ?, ended_at = ? WHERE op_id = ?",
            (at, at, op_id),
        )


def record_outcome(
    scope: Coverage,
    proof: VerifiedAccount,
    target: TargetCheck,
    unseen: UnseenInstance | None,
    at: int,
) -> None:
    """Record the disappearance, or for a forgotten unseen instance only an end."""
    if unseen is None:
        record_disappearance(scope, proof, target, at)
    else:
        _abandon_cleanup(scope, unseen.attempt_id, at)


def verdict(db: sqlite3.Connection, intent: Deletion, report: DeleteReport) -> str:
    """Classify one reply; none confirms the deletion of an unseen instance."""
    outcome = classify(intent, report)
    if outcome == "confirmed" and unseen_instance(db, intent.identity, intent.kind):
        return "uncertain"
    return outcome
