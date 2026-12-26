#!/usr/bin/env python3
# Imported by deletion settlement: what may end an unseen instance's state.
"""An instance never shown is forgotten, or deleted on an acknowledged delete."""

from typing import TYPE_CHECKING

from compute_ops.core.state.awaited_absence import settles_unseen
from compute_ops.core.state.cleanup import record_disappearance
from compute_ops.core.state.cleanup_end import end_cleanup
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


def require_settleable(
    db: sqlite3.Connection,
    target: TargetCheck,
    outcome: DeleteOutcome,
    *,
    sighted: bool,
) -> UnseenInstance | None:
    """Refuse to settle an unseen target; return it if it is being forgotten.

    Beside a forget, only the deletion which ``settles_unseen`` allows passes,
    and it is recorded like that of any instance; ``sighted`` is the settling
    proof's. A caller that gets here with anything else should have decided
    earlier. Ask before the deletion's marker is closed.
    """
    unseen = unseen_instance(db, target.identity, target.kind)
    if unseen is None or outcome is DeleteOutcome.FORGOTTEN:
        return unseen
    deleted = outcome is DeleteOutcome.DELETED
    if deleted and settles_unseen(db, unseen, sighted=sighted):
        return None
    message = f"The provider has never shown {unseen}; it stays pending"
    raise StateError(message)


def _abandon_cleanup(scope: Coverage, attempt_id: str, at: int) -> None:
    """End a forgotten instance's rental without recording anything as gone.

    Nothing is cleaned up automatically afterwards, its volume included.
    """
    db = scope.db
    op_id = db.execute(
        "SELECT op_id FROM attempt WHERE attempt_id = ?", (attempt_id,)
    ).fetchone()[0]
    if end_cleanup(db, op_id, at):
        scope.require(op_id)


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
    """Classify one reply; none by itself confirms an unseen instance's deletion."""
    outcome = classify(intent, report)
    if outcome == "confirmed" and unseen_instance(db, intent.identity, intent.kind):
        return "uncertain"
    return outcome
