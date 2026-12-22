#!/usr/bin/env python3
# Record a verified host key for an instance's slot, from an exact earlier preview.
"""Intent first, then one atomic publication, then trust only once it is durable."""

from typing import TYPE_CHECKING

from compute_ops.core.known_host_record import exact_record
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.operation_write import Decision
from compute_ops.core.state.pin_evidence import PinRequest
from compute_ops.core.state.pin_first_files import stage_first
from compute_ops.core.state.pin_first_write import payload_or_none
from compute_ops.core.state.pin_paths import pinned_hosts, writer_tree
from compute_ops.core.state.pin_payload import payload_in
from compute_ops.core.state.pin_replace_gate import Clock, committing, current_stamp
from compute_ops.core.state.pin_replace_sibling import LeftoverError, sibling_name
from compute_ops.core.state.pin_settlement import settle_pin
from compute_ops.core.state.pin_sync import read_synced_pin
from compute_ops.core.state.pin_writes import begin_pin
from compute_ops.core.state.pins import host_key
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import stamp

if TYPE_CHECKING:
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.pin_evidence import PendingPin, PinFile
    from compute_ops.core.state.pin_files import Reader
    from compute_ops.core.state.pin_first_preview import FirstPlan, FirstPreview
    from compute_ops.providers.base.verified_account import VerifiedAccount


def _unchanged(owner: WriterLock, preview: FirstPreview) -> None:
    """Refuse unless stamp, key row, file bytes and recovery mode are as previewed."""
    slot = preview.target.slot
    with writer_tree(owner) as tree, snapshot(tree) as db:
        same = (
            stamp(db) == preview.seen
            and host_key(db, slot) == preview.saved
            and payload_or_none(tree, slot) == preview.before
        )
        recovering = pending_recovery(db) is not None
    if not same or recovering != preview.recovering:
        message = "The pin state changed since it was shown; nothing was recorded"
        raise StateError(message)


def settle_first(
    owner: WriterLock,
    proof: VerifiedAccount,
    pending: PendingPin,
    reader: Reader,
    clock: Clock,
) -> PinFile:
    """Sync, prove the same bytes hold the key and name the endpoint, then record."""
    target = pending.request.target
    host, _, port = target.endpoint.rpartition(":")
    with writer_tree(owner) as tree:
        first = payload_in(tree, target.slot)
    seen = read_synced_pin(owner, target, reader)
    with writer_tree(owner) as tree:
        second = payload_in(tree, target.slot)
    if seen.fingerprint != pending.request.expected_fingerprint or first != second:
        message = "The slot file is not the verified key as read; nothing was trusted"
        raise StateError(message)
    exact_record(second, host, int(port))
    at = clock()
    decision = Decision(current_stamp(owner), proof, at)
    with committing(owner, target.instance, decision) as db:
        settle_pin(db, proof, pending, seen, at)
    return seen


def record_first(
    owner: WriterLock,
    proof: VerifiedAccount,
    plan: FirstPlan,
    reader: Reader,
    clock: Clock,
) -> PinFile:
    """Commit the intent, publish the record, then trust the verified key.

    No provider or observer call belongs here. A refusal before the intent
    changes nothing; one after it leaves a pending intent, never trust, which
    only ``resolve_recording`` may settle or cancel.
    """
    preview = plan.preview
    target = preview.target
    _unchanged(owner, preview)
    with writer_tree(owner) as tree, pinned_hosts(tree) as hosts:
        if hosts.lookup(sibling_name(target.slot)) is not None:
            message = "A sibling file already exists for this slot; inspect it first"
            raise LeftoverError(message)
    request = PinRequest(target, expected_fingerprint=plan.expected)
    at = clock()
    with committing(owner, target.instance, Decision(preview.seen, proof, at)) as db:
        pending = begin_pin(db, proof, request, preview.previous, at)
    stage_first(owner, pending, plan.record, reader, preview.previous)
    return settle_first(owner, proof, pending, reader, clock)
