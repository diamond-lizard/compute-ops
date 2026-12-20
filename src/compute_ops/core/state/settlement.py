#!/usr/bin/env python3
# Settle a specific unresolved attempt without granting permission to spend.
"""Only a locked negative recheck and deliberate consent can release uncertainty."""

from typing import TYPE_CHECKING

from compute_ops.core.state.attempts import (
    Attempt,
    AttemptStatus,
    authorize,
    read_attempt,
)
from compute_ops.core.state.operations_store import finish_failed_create
from compute_ops.core.state.recovery import require_normal
from compute_ops.core.state.release_evidence import ReleaseReason, Settlement
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.values import checked_integer
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.providers.base.verified_account import VerifiedAccount


def _check_prompt(db: sqlite3.Connection, attempt: Attempt) -> None:
    """Retry or quit applies only to a failed instance with no cleanup left."""
    ready = db.execute(
        "SELECT 1 FROM rental WHERE op_id = ? "
        "AND volume_cleanup IN ('none', 'settled')",
        (attempt.op_id,),
    ).fetchone()
    if (
        not ready
        or attempt.status is not AttemptStatus.UNCLEAR
        or attempt.quote.kind is not ResourceKind.INSTANCE
    ):
        message = "Retry or quit requires an unclear instance with no pending cleanup"
        raise StateError(message)

    # Exhaustion stops automatic cleanup; it does not disprove an occupant.
    # A refusal resolves that try's effect, not the volume's disappearance.
    in_use = db.execute(
        "SELECT 1 FROM instance_terms i "
        "JOIN attempt v ON v.attempt_id = i.fresh_attempt_id "
        "JOIN deletion d ON d.provider = v.provider AND d.kind = 'volume' "
        "AND d.native_id = v.result_id JOIN delete_try t USING (delete_id) "
        "WHERE i.attempt_id = ? AND v.gone_at IS NULL AND d.resolved_at IS NULL "
        "AND t.reason_code = 'in_use' LIMIT 1",
        (attempt.attempt_id,),
    ).fetchone()
    if in_use:
        message = "Volume reported in use; investigate before manual settlement"
        raise StateError(message)


def release_attempt(
    db: sqlite3.Connection,
    proof: VerifiedAccount,
    evidence: Settlement,
    at: int,
) -> None:
    """Record an explicit release, never treating a negative result as a refusal."""
    attempt = read_attempt(db, evidence.attempt_id)
    authorize(db, proof, attempt.provider)
    kind = attempt.quote.kind
    reason = evidence.decision
    if evidence.negative is not True or reason is None:
        message = "Release requires explicit consent and a verified negative recheck"
        raise StateError(message)
    if kind is not evidence.kind or attempt.label != evidence.label:
        message = "Settlement target does not match the original attempt"
        raise StateError(message)
    if attempt.status is AttemptStatus.RELEASED:
        return
    if attempt.status not in (AttemptStatus.UNCONFIRMED, AttemptStatus.UNCLEAR):
        message = "Cannot release a resolved attempt"
        raise StateError(message)
    if reason is not ReleaseReason.SETTLEMENT:
        require_normal(db)
        _check_prompt(db, attempt)
    db.execute(
        "INSERT INTO attempt_release "
        "(attempt_id, provider, kind, label, released_at, reason) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (
            attempt.attempt_id,
            proof.provider,
            kind.value,
            attempt.label,
            checked_integer(at),
            reason.value,
        ),
    )
    db.execute(
        "UPDATE attempt SET status = 'released', changed_at = ? WHERE attempt_id = ?",
        (at, attempt.attempt_id),
    )
    finish_failed_create(db, attempt.op_id, at)
