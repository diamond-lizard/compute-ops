#!/usr/bin/env python3
# Replace a recorded host key under the writer, from an exact earlier preview.
"""The swap compares the preview again, then commits intent, file and settlement."""

from typing import TYPE_CHECKING

from vast_engine.state.database import snapshot
from vast_engine.state.operation_write import Decision
from vast_engine.state.pin_evidence import PinRequest
from vast_engine.state.pin_paths import pinned_hosts, writer_tree
from vast_engine.state.pin_payload import payload_in
from vast_engine.state.pin_replace import begin_replacement
from vast_engine.state.pin_replace_files import stage_replacement
from vast_engine.state.pin_replace_gate import Clock, committing, settle_new
from vast_engine.state.pin_replace_sibling import LeftoverError, sibling_name
from vast_engine.state.pins import host_key
from vast_engine.state.recovery import pending_recovery
from vast_engine.state.schema import StateError
from vast_engine.state.transactions import stamp

if TYPE_CHECKING:
    from vast_engine.state.bindings import VerifiedAccount
    from vast_engine.state.locks import WriterLock
    from vast_engine.state.pin_evidence import PinFile
    from vast_engine.state.pin_files import Reader
    from vast_engine.state.pin_preview import Preview, Replacement


def _unchanged(owner: WriterLock, preview: Preview) -> None:
    """Refuse unless stamp, key row, file bytes and recovery mode are as previewed."""
    slot = preview.target.slot
    with writer_tree(owner) as tree, snapshot(tree) as db:
        same = (
            stamp(db) == preview.seen
            and host_key(db, slot) == preview.saved
            and payload_in(tree, slot) == preview.before
        )
        recovering = pending_recovery(db) is not None
    if not same:
        message = "The recorded key changed since it was shown; nothing was replaced"
        raise StateError(message)
    if recovering != preview.recovering:
        message = "The recovery state changed since it was shown; nothing was replaced"
        raise StateError(message)


def replace_key(
    owner: WriterLock,
    proof: VerifiedAccount,
    plan: Replacement,
    reader: Reader,
    clock: Clock,
) -> PinFile:
    """Commit the intent, swap the file, then record the verified new key.

    No provider or observer call belongs here. A refusal before the intent
    changes nothing; one after it leaves a pending replacement that only
    ``resolve_replacement`` may settle or cancel.
    """
    preview = plan.preview
    target = preview.target
    _unchanged(owner, preview)
    with writer_tree(owner) as tree, pinned_hosts(tree) as hosts:
        if hosts.lookup(sibling_name(target.slot)) is not None:
            message = "A replacement sibling already exists; inspect it first"
            raise LeftoverError(message)
    request = PinRequest(target, expected_fingerprint=plan.new)
    at = clock()
    with committing(owner, target.instance, Decision(preview.seen, proof, at)) as db:
        pending = begin_replacement(db, proof, request, preview.saved.file, at)
    stage_replacement(owner, pending, plan.record, reader)
    return settle_new(owner, proof, pending, reader, clock)
