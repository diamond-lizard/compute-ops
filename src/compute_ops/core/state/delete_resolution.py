#!/usr/bin/env python3
# Distinguish successful deletion from later observations and explicit forgetting.
"""Conclusive absence settles effects but never silently clears stale records."""

from typing import TYPE_CHECKING

from compute_ops.core.state.attempts import authorize
from compute_ops.core.state.awaited_absence import awaits_absence
from compute_ops.core.state.delete_markers import close_marker
from compute_ops.core.state.deletion_types import DeleteOutcome, Presence, TargetCheck
from compute_ops.core.state.removal import remove_record
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.unseen_settlement import record_outcome, require_settleable
from compute_ops.core.state.values import checked_integer

if TYPE_CHECKING:
    from compute_ops.core.state.operation_ids import Coverage
    from compute_ops.providers.base.verified_account import VerifiedAccount


def settle_target(
    scope: Coverage,
    proof: VerifiedAccount,
    target: TargetCheck,
    outcome: DeleteOutcome,
    at: int,
) -> None:
    """Apply conclusive evidence to all outstanding markers for this exact key."""
    db = scope.db
    authorize(db, proof, target.identity.provider)
    if target.presence is not Presence.ABSENT:
        message = "Only verified absence permits local settlement"
        raise StateError(message)
    checked_integer(at)
    sighted = proof.sees_every_instance
    forgotten = require_settleable(db, target, outcome, sighted=sighted)
    markers = db.execute(
        "SELECT delete_id, op_id, outcome FROM deletion WHERE provider = ? "
        "AND kind = ? AND native_id = ? AND resolved_at IS NULL",
        target.key,
    ).fetchall()
    for delete_id, op_id, prior in markers:
        if prior != outcome.value:
            close_marker(db, delete_id, op_id, outcome, at)
    record_outcome(scope, proof, target, forgotten, at)
    if outcome is not DeleteOutcome.GONE:
        remove_record(db, target)


def observe_absence(
    scope: Coverage,
    proof: VerifiedAccount,
    check: TargetCheck,
    at: int,
    *,
    forget_confirmed: bool = False,
) -> None:
    """Retain disappeared targets until a separately confirmed, rechecked forget.

    An acknowledged instance delete makes the absence a deletion, not a
    disappearance.
    """
    outcome = DeleteOutcome.GONE
    if awaits_absence(scope.db, check):
        outcome = DeleteOutcome.DELETED
    if forget_confirmed is True:
        outcome = DeleteOutcome.FORGOTTEN
    settle_target(scope, proof, check, outcome, at)
