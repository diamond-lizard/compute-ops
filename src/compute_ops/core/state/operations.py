#!/usr/bin/env python3
# Start and resume durable operations under one library writer.
"""Keep the execution lock across service calls, never a transaction or guard."""

from contextlib import ExitStack
from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import uuid4

from compute_ops.core.state import operation_ids, operation_locks
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.delete_intent import Consent, authorize_delete
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.deletions import Deletion
from compute_ops.core.state.dispatch import start_rental
from compute_ops.core.state.installation import installation
from compute_ops.core.state.operation_ids import (
    IdGenerator,
    OperationIds,
    RecoveryApproval,
)
from compute_ops.core.state.operation_state import check_stamp, require_resumable
from compute_ops.core.state.operation_sweep import sweep
from compute_ops.core.state.operation_write import Decision, write
from compute_ops.core.state.recovery_progress import Action
from compute_ops.core.state.sightings import record_sighting

if TYPE_CHECKING:
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.state.creation_request import CreateRequest
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.rental import Rental


@dataclass(frozen=True, slots=True)
class RentalStart:
    """Accepted policy and first dispatch, including a fresh volume if needed."""

    policy: Rental
    request: CreateRequest


def begin(
    owner: WriterLock,
    decision: Decision,
    request: RentalStart | Consent,
    *,
    generate: IdGenerator = uuid4,
) -> Attempt | Deletion:
    """Acquire the new identity before publishing its first transaction."""
    owner.activity.require_idle()
    sweep(owner)
    with installation(owner.root, owner, exclusive=True) as tree, ExitStack() as files:
        with snapshot(tree) as db:
            check_stamp(db, decision.expected)
            op_id = operation_ids.allocate_id(db, generate)
            audit = (
                decision.resolution(db, request.target, Action.AUTHORIZE)
                if isinstance(request, Consent)
                else None
            )
        operation_locks.acquire(files, tree, op_id, new=True)
        with write(tree, decision, audit) as db:
            slot = OperationIds(db, op_id, generate)
            result = _insert(slot, decision, request)
        owner.activity.retain(op_id, files)
        if audit is not None and isinstance(result, Deletion):
            owner.activity.approval = RecoveryApproval(
                result.delete_id, decision.expected
            )
    return result


def _insert(
    slot: OperationIds,
    decision: Decision,
    request: RentalStart | Consent,
) -> Attempt | Deletion:
    proof, at = decision.proof, decision.at
    if isinstance(request, Consent):
        intent = authorize_delete(slot, proof, request, at)
        if request.target.presence is Presence.LIVE:
            record_sighting(slot.db, intent.identity, intent.kind, at)
        return intent
    return start_rental(slot, proof, request.policy, request.request, at)


def resume(owner: WriterLock, decision: Decision, op_id: str) -> None:
    """Reacquire unfinished work for inspection, not authority to retry a send."""
    owner.activity.require_idle()
    with installation(owner.root, owner, exclusive=True) as tree, ExitStack() as files:
        with snapshot(tree) as db:
            check_stamp(db, decision.expected)
            require_resumable(db, op_id, decision.proof)
        operation_locks.acquire(files, tree, op_id, new=False)
        with snapshot(tree) as db:
            check_stamp(db, decision.expected)
            require_resumable(db, op_id, decision.proof)
        owner.activity.retain(op_id, files)
