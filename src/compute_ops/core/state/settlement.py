#!/usr/bin/env python3
# Settle a specific unresolved attempt without granting permission to spend.
"""Only a locked negative recheck and deliberate consent can release uncertainty."""

from typing import TYPE_CHECKING

from compute_ops.core.state.attempts import AttemptStatus, authorize, read_attempt
from compute_ops.core.state.operations_store import finish_failed_create
from compute_ops.core.state.recovery import require_normal
from compute_ops.core.state.release_evidence import ReleaseReason, Settlement
from compute_ops.core.state.retry_quit_guard import require_choice
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.values import checked_integer

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.providers.base.verified_account import VerifiedAccount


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
        require_choice(db, attempt)
    # A disowned or otherwise owned candidate is not evidence about this rental.
    disowned = evidence.dismissed or attempt.candidate_claimed
    db.execute(
        "INSERT INTO attempt_release "
        "(attempt_id, provider, kind, label, released_at, reason, candidate_id) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            attempt.attempt_id,
            proof.provider,
            kind.value,
            attempt.label,
            checked_integer(at),
            reason.value,
            None if disowned else attempt.candidate_id,
        ),
    )
    db.execute(
        "UPDATE attempt SET status = 'released', changed_at = ? WHERE attempt_id = ?",
        (at, attempt.attempt_id),
    )
    finish_failed_create(db, attempt.op_id, at)
