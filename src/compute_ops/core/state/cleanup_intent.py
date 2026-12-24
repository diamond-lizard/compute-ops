#!/usr/bin/env python3
# Authorize one verified live cleanup target using its original rental budget.
"""Repeated recovery resumes the same instruction and never refreshes its limit."""

from typing import TYPE_CHECKING

from compute_ops.core.state.attempts import authorize
from compute_ops.core.state.cleanup_gate import require_target
from compute_ops.core.state.cleanup_state import cleanup_state
from compute_ops.core.state.delete_intent import insert_intent
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.deletions import Deletion, pending_for
from compute_ops.core.state.operation_ids import OperationIds
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.sightings import record_sighting
from compute_ops.core.state.values import checked_integer

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.deletion_types import TargetCheck
    from compute_ops.providers.base.verified_account import VerifiedAccount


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
    if check.presence is Presence.LIVE:
        record_sighting(db, check.identity, check.kind, at)
    current = pending_for(db, check)
    if current is not None and current.op_id != op_id:
        message = "Resolve the other pending deletion first"
        raise StateError(message)
    if current is not None:
        return current
    return insert_intent(
        OperationIds(db, op_id), check, work.budget, checked_integer(at)
    )
