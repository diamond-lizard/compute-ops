#!/usr/bin/env python3
# Consume a single rate-limit continuation or settle an interrupted wait.
"""Read-only recovery of a wait never yields permission to repeat a request."""

from typing import TYPE_CHECKING

from compute_ops.core.state.attempts import Attempt, authorize, read_attempt
from compute_ops.core.state.dispatch import record_dispatch
from compute_ops.core.state.operation_ids import OperationIds
from compute_ops.core.state.operations_store import finish_failed_create
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.values import checked_integer

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.creation_request import CreateRequest
    from compute_ops.core.state.rejections import RetryWindow
    from compute_ops.providers.base.verified_account import VerifiedAccount


def retry_wait(
    db: sqlite3.Connection,
    proof: VerifiedAccount,
    attempt_id: str,
    continuation: tuple[RetryWindow, CreateRequest] | None,
    at: int,
) -> Attempt | None:
    """Continue the original loop only; pass None after interruption or failure."""
    previous = read_attempt(db, attempt_id)
    authorize(db, proof, previous.provider)
    checked_integer(at)
    waiting = db.execute(
        "SELECT 1 FROM rental JOIN operation USING (op_id) WHERE op_id = ? "
        "AND retry_attempt_id = ? AND stage = 'retry_wait' AND disposition = 'open'",
        (previous.op_id, attempt_id),
    ).fetchone()
    if not waiting:
        message = "No current rate rejection for this attempt"
        raise StateError(message)
    if continuation is None:
        finish_failed_create(db, previous.op_id, at)
        return None
    window, rechecked = continuation
    if window.attempt_id != attempt_id:
        message = "Rate rejection belongs to another attempt"
        raise StateError(message)
    if previous.quote != rechecked.quote:
        finish_failed_create(db, previous.op_id, at)
        return None
    db.execute(
        "UPDATE rental SET retry_attempt_id = NULL WHERE op_id = ?",
        (previous.op_id,),
    )
    db.execute(
        "UPDATE operation SET stage = ?, changed_at = ? WHERE op_id = ?",
        (f"{rechecked.quote.kind.value}_create", at, previous.op_id),
    )
    return record_dispatch(OperationIds(db, previous.op_id), proof, rechecked, at)
