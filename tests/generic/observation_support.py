#!/usr/bin/env python3
# Exercise durable startup stages with disposable provider evidence and make pytest.
"""Drive the same rental from creation through pin recording, mount and cleanup."""

from dataclasses import replace
from typing import TYPE_CHECKING

from attempt_support import FRESH, INSTANCE, identified, prepared
from deletion_support import DISK, LIVE
from operation_support import decision, start, update
from state_support import ACCOUNT

from compute_ops.core.state.bootstrap import record_ssh
from compute_ops.core.state.cleanup import recover_rental
from compute_ops.core.state.cleanup_intent import authorize_cleanup
from compute_ops.core.state.completion import (
    MountEvidence,
    complete_rental,
    record_mount,
)
from compute_ops.core.state.confirmation import confirm
from compute_ops.core.state.delete_evidence import DeleteReport, Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.dispatch import record_dispatch
from compute_ops.core.state.operation_effects import Receipt
from compute_ops.core.state.operation_handoff import debit, settle
from compute_ops.core.state.operation_ids import OperationIds
from compute_ops.core.state.pin_evidence import PinFile, PinRequest, PinTarget
from compute_ops.core.state.pin_settlement import settle_pin
from compute_ops.core.state.pin_writes import begin_pin
from compute_ops.core.state.rental import MountLevel
from compute_ops.core.state.snapshots import observe

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.operation_observations import ObservedOperation


def only(root: Path) -> ObservedOperation:
    """Require exactly one current operation, even if its owner died."""
    (item,) = observe(root).operations
    return item


def advance(owner: WriterLock, stop: str) -> str:
    """Stop at a precise transaction boundary under the same writer and operation."""
    volume = start(owner, FRESH)
    op_id = volume.op_id
    if stop == "volume_create":
        return op_id
    with update(owner) as db:
        confirm(db, ACCOUNT, identified(volume, DISK.identity.native_id, 2))
    with update(owner) as db:
        sent = record_dispatch(OperationIds(db, op_id), ACCOUNT, prepared(INSTANCE), 3)
    if stop == "instance_create":
        return op_id
    with update(owner) as db:
        result = confirm(db, ACCOUNT, identified(sent, LIVE.identity.native_id, 4))
    if stop.startswith("cleanup_"):
        _cleanup(owner, op_id, stop)
        return op_id
    assert result.slot is not None
    target = PinTarget(LIVE.identity, result.slot, "example.invalid:22")
    request = PinRequest(target, attempt_id=sent.attempt_id)
    with update(owner) as db:
        pending = begin_pin(db, ACCOUNT, request, PinFile(target, None), 5)
    if stop == "ssh":
        return op_id
    with update(owner) as db:
        record_ssh(db, ACCOUNT, pending, 6)
    with update(owner) as db:
        settle_pin(db, ACCOUNT, pending, PinFile(target, "SHA256:first"), 7)
    if stop == "mount":
        return op_id
    proof = MountEvidence(LIVE.identity, DISK.identity, "/data dir//", MountLevel.EXACT)
    with update(owner) as db:
        record_mount(db, ACCOUNT, sent.attempt_id, proof, 8)
    if stop == "successful":
        with update(owner) as db:
            complete_rental(db, ACCOUNT, sent.attempt_id, 9)
    return op_id


def _cleanup(owner: WriterLock, op_id: str, stop: str) -> None:
    """Keep the first refusal visible during a subsequent in-flight deletion."""
    with update(owner) as db:
        recover_rental(db, ACCOUNT, op_id, 5)
    with update(owner) as db:
        intent = authorize_cleanup(db, ACCOUNT, op_id, LIVE, 6)
    first = debit(owner, decision(owner, 7), intent, LIVE)
    settle(owner, decision(owner, 8), Receipt(first, DeleteReport(Reply.REFUSED)))
    (latest,) = only(owner.root).work.deletions
    second = debit(owner, decision(owner, 9), latest, LIVE)
    if stop == "cleanup_volume":
        gone = replace(LIVE, presence=Presence.ABSENT)
        reply = DeleteReport(Reply.NOT_FOUND, gone)
        settle(owner, decision(owner, 10), Receipt(second, reply))
