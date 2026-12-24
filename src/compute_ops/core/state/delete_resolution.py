#!/usr/bin/env python3
# Distinguish successful deletion from later observations and explicit forgetting.
"""Conclusive absence settles effects but never silently clears stale records."""

from typing import TYPE_CHECKING

from compute_ops.core.state.attempts import authorize
from compute_ops.core.state.deletion_types import DeleteOutcome, Presence, TargetCheck
from compute_ops.core.state.removal import remove_record
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.unseen_settlement import record_outcome, require_forgotten
from compute_ops.core.state.values import checked_integer

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.operation_ids import Coverage
    from compute_ops.providers.base.verified_account import VerifiedAccount


def _close_marker(
    db: sqlite3.Connection,
    delete_id: str,
    op_id: str,
    outcome: DeleteOutcome,
    at: int,
) -> None:
    """Settle every earlier uncertain effect, retaining the original try outcomes."""
    db.execute(
        "UPDATE delete_try SET outcome = 'uncertain', reason_code = 'interrupted', "
        "observed_at = ? WHERE delete_id = ? AND outcome = 'in_flight'",
        (at, delete_id),
    )
    db.execute(
        "UPDATE delete_try SET effect_resolved_at = ? "
        "WHERE delete_id = ? AND effect_resolved_at IS NULL",
        (at, delete_id),
    )
    gone = outcome is DeleteOutcome.GONE
    db.execute(
        "UPDATE deletion SET outcome = CASE WHEN ? = 'deleted' AND "
        "(retired_at IS NOT NULL OR outcome <> 'pending') THEN outcome ELSE ? END, "
        "changed_at = ?, resolved_at = ? WHERE delete_id = ?",
        (outcome.value, outcome.value, at, None if gone else at, delete_id),
    )
    disposition = "successful" if outcome is DeleteOutcome.DELETED else "failed"
    db.execute(
        "UPDATE operation SET disposition = ?, stage = 'completion', "
        "changed_at = ?, ended_at = ? WHERE op_id = ? AND purpose = 'destruction' "
        "AND disposition = 'open'",
        (disposition, at, at, op_id),
    )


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
    unseen = require_forgotten(db, target, outcome)
    markers = db.execute(
        "SELECT delete_id, op_id, outcome FROM deletion WHERE provider = ? "
        "AND kind = ? AND native_id = ? AND resolved_at IS NULL",
        target.key,
    ).fetchall()
    for delete_id, op_id, prior in markers:
        if prior != outcome.value:
            _close_marker(db, delete_id, op_id, outcome, at)
    record_outcome(scope, proof, target, unseen, at)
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
    """Retain disappeared targets until a separately confirmed, rechecked forget."""
    outcome = DeleteOutcome.GONE
    if forget_confirmed is True:
        outcome = DeleteOutcome.FORGOTTEN
    settle_target(scope, proof, check, outcome, at)
