#!/usr/bin/env python3
# Resolve a charged request or classify an interrupted attempt after a fresh check.
"""A later observation of a live resource cannot cancel a possible delete."""

from typing import TYPE_CHECKING

from compute_ops.core.state.delete_evidence import (
    Debit,
    DeleteReport,
    repeat_reply,
)
from compute_ops.core.state.delete_resolution import observe_absence, settle_target
from compute_ops.core.state.delete_tries import authorized_delete, finish_failed_try
from compute_ops.core.state.deletion_types import DeleteOutcome, Presence, TargetCheck
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.send_first import holds_absence, note_listed
from compute_ops.core.state.unseen_settlement import verdict
from compute_ops.core.state.values import checked_integer

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.deletions import Deletion
    from compute_ops.core.state.operation_ids import Coverage
    from compute_ops.providers.base.verified_account import VerifiedAccount


def _finish(
    db: sqlite3.Connection, intent: Deletion, outcome: str, reason: str, at: int
) -> None:
    """Resolve only the current committed debit; preserve every prior risk."""
    updated = db.execute(
        "UPDATE delete_try SET outcome = ?, reason_code = ?, observed_at = ?, "
        "effect_resolved_at = ? WHERE delete_id = ? AND ordinal = ? "
        "AND outcome = 'in_flight' "
        "AND charged_revision < (SELECT revision FROM installation)",
        (
            outcome,
            reason,
            checked_integer(at),
            None if outcome == "uncertain" else at,
            intent.delete_id,
            intent.spent,
        ),
    )
    if updated.rowcount != 1:
        message = "No committed in-flight try for this result"
        raise StateError(message)
    if outcome != "confirmed":
        finish_failed_try(db, intent, at)


def record_reply(
    scope: Coverage,
    proof: VerifiedAccount,
    debit: Debit,
    report: DeleteReport,
    at: int,
) -> None:
    """Record the outcome of a specific dispatch, never another try's reply."""
    db = scope.db
    intent = authorized_delete(db, proof, debit.delete_id)
    scope.require(intent.op_id)
    if debit.ordinal != intent.spent:
        message = "Reply does not match the current deletion try"
        raise StateError(message)
    outcome = verdict(db, intent, report)
    note_listed(db, report.listing, at)
    if not intent.in_flight and repeat_reply(db, debit, outcome, report.reply):
        return
    intent.require_pending()
    _finish(db, intent, outcome, report.reply.value, at)
    if outcome == "confirmed":
        target = TargetCheck(intent.identity, intent.kind, Presence.ABSENT)
        settle_target(scope, proof, target, DeleteOutcome.DELETED, at)


def reconcile_delete(
    scope: Coverage,
    proof: VerifiedAccount,
    delete_id: str,
    check: TargetCheck,
    at: int,
) -> None:
    """Stop on absence, hold on uncertainty and never refund a try."""
    db = scope.db
    intent = authorized_delete(db, proof, delete_id)
    scope.require(intent.op_id)
    intent.require_pending()
    intent.check_target(check)
    note_listed(db, check, at)
    sighted = proof.sees_every_instance
    held = holds_absence(db, check.identity, check.kind, sighted=sighted)
    if check.presence is Presence.ABSENT and not held:
        observe_absence(scope, proof, check, at)
    elif check.presence is not Presence.UNKNOWN and intent.in_flight:
        _finish(db, intent, "uncertain", "interrupted", at)
