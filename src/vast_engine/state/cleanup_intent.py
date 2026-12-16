#!/usr/bin/env python3
# Authorize one verified live cleanup target using its original rental budget.
"""Repeated recovery resumes the same instruction and never refreshes its limit."""

from typing import TYPE_CHECKING

from vast_engine.state.attempts import authorize
from vast_engine.state.cleanup_gate import require_target
from vast_engine.state.cleanup_state import cleanup_state
from vast_engine.state.delete_intent import insert_intent
from vast_engine.state.deletions import Deletion, pending_for
from vast_engine.state.operation_ids import OperationIds
from vast_engine.state.schema import StateError
from vast_engine.state.values import checked_integer

if TYPE_CHECKING:
    import sqlite3

    from vast_engine.state.bindings import VerifiedAccount
    from vast_engine.state.deletion_types import TargetCheck


def authorize_cleanup(
    db: sqlite3.Connection,
    proof: VerifiedAccount,
    op_id: str,
    check: TargetCheck,
    at: int,
) -> Deletion:
    """Resume or create the instruction for the next failed-rental obligation."""
    work = cleanup_state(db, op_id)
    authorize(db, proof, work.provider)
    require_target(db, work, check)
    current = pending_for(db, check)
    if current is not None and current.op_id != op_id:
        message = "Resolve the other pending deletion first"
        raise StateError(message)
    if current is not None:
        return current
    return insert_intent(
        OperationIds(db, op_id), check, work.budget, checked_integer(at)
    )
