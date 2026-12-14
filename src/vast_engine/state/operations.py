#!/usr/bin/env python3
# Start, resume and retire durable operations under one library writer.
"""Keep the execution lock across service calls, never a transaction or guard."""

from contextlib import ExitStack
from dataclasses import dataclass
from uuid import uuid4

from vast_engine.state import operation_ids, operation_locks
from vast_engine.state.attempts import Attempt
from vast_engine.state.creation_request import CreateRequest
from vast_engine.state.database import snapshot
from vast_engine.state.delete_intent import Consent, authorize_delete
from vast_engine.state.deletions import Deletion
from vast_engine.state.dispatch import start_rental
from vast_engine.state.installation import installation
from vast_engine.state.locks import WriterLock
from vast_engine.state.operation_ids import IdGenerator, OperationIds, RecoveryApproval
from vast_engine.state.operation_state import (
    check_stamp,
    require_obsolete,
    require_resumable,
)
from vast_engine.state.operation_write import Decision, write
from vast_engine.state.recovery_progress import Action
from vast_engine.state.rental import Rental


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
    with installation(owner.root, owner, exclusive=True) as tree, ExitStack() as files:
        with snapshot(tree.path) as db:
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
        return authorize_delete(slot, proof, request, at)
    return start_rental(slot, proof, request.policy, request.request, at)


def resume(owner: WriterLock, decision: Decision, op_id: str) -> None:
    """Reacquire unfinished work for inspection, not authority to retry a send."""
    owner.activity.require_idle()
    with installation(owner.root, owner, exclusive=True) as tree, ExitStack() as files:
        with snapshot(tree.path) as db:
            check_stamp(db, decision.expected)
            require_resumable(db, op_id, decision.proof)
        operation_locks.acquire(files, tree, op_id, new=False)
        with snapshot(tree.path) as db:
            check_stamp(db, decision.expected)
            require_resumable(db, op_id, decision.proof)
        owner.activity.retain(op_id, files)


def retire(owner: WriterLock, op_id: str) -> bool:
    """Remove only provably obsolete objects, independently of history transfer."""
    owner.activity.require_idle()
    with installation(owner.root, owner, exclusive=True) as tree:
        with snapshot(tree.path) as db:
            require_obsolete(db, op_id)
        return operation_locks.remove_idle(tree, op_id)
