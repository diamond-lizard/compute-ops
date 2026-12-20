#!/usr/bin/env python3
# Handle proven negative replies inside the active rental's write transaction.
"""Only a proven rate rejection in the original live loop permits a repeat."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.core.state.attempts import AttemptStatus, authorize, read_attempt
from compute_ops.core.state.operations_store import finish_failed_create
from compute_ops.core.state.recovery import require_normal
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.values import checked_integer

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.providers.base.verified_account import VerifiedAccount


class Rejection(StrEnum):
    """Facts established by an adapter, never inferred from an HTTP status alone."""

    REFUSED = "refused"
    RATE_LIMIT = "rate_limit"


@dataclass(frozen=True, slots=True)
class RetryWindow:
    """In-memory handoff to the original rate-limited loop, never read from SQL."""

    attempt_id: str


def reject(
    db: sqlite3.Connection,
    proof: VerifiedAccount,
    attempt_id: str,
    reason: Rejection,
    at: int,
) -> RetryWindow | None:
    """Abandon one refused attempt, retaining the rental only for a bounded retry."""
    require_normal(db)
    attempt = read_attempt(db, attempt_id)
    authorize(db, proof, attempt.provider)
    if attempt.status is not AttemptStatus.UNCONFIRMED:
        message = "Only an unconfirmed dispatch can be rejected"
        raise StateError(message)
    db.execute(
        "UPDATE attempt SET status = 'abandoned', outcome_code = ?, changed_at = ? "
        "WHERE attempt_id = ?",
        (reason.value, checked_integer(at), attempt_id),
    )
    remaining = db.execute(
        "SELECT create_limit > (SELECT count(*) FROM attempt "
        "WHERE op_id = ? AND kind = ?) FROM rental WHERE op_id = ?",
        (attempt.op_id, attempt.quote.kind.value, attempt.op_id),
    ).fetchone()
    if reason is not Rejection.RATE_LIMIT or not remaining[0]:
        finish_failed_create(db, attempt.op_id, at)
        return None
    db.execute(
        "UPDATE rental SET retry_attempt_id = ? WHERE op_id = ?",
        (attempt_id, attempt.op_id),
    )
    db.execute(
        "UPDATE operation SET stage = 'retry_wait', changed_at = ? WHERE op_id = ?",
        (at, attempt.op_id),
    )
    return RetryWindow(attempt_id)
