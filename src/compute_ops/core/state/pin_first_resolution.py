#!/usr/bin/env python3
# Finish or cancel an interrupted host-key recording from exact local evidence.
"""Never opens a new intent: only the verified new key or the old state resolves."""

from typing import TYPE_CHECKING

from compute_ops.core.known_host_record import exact_record
from compute_ops.core.state.attempts import authorize
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.operation_write import Decision
from compute_ops.core.state.pin_evidence import PinFile
from compute_ops.core.state.pin_files import read_pin
from compute_ops.core.state.pin_first import settle_first
from compute_ops.core.state.pin_paths import writer_tree
from compute_ops.core.state.pin_payload import payload_in
from compute_ops.core.state.pin_replace_gate import Clock, committing, current_stamp
from compute_ops.core.state.pin_replace_pending import replacing
from compute_ops.core.state.pin_replace_sibling import discard_leftover
from compute_ops.core.state.pin_settlement import abandon_replacement, settle_pin
from compute_ops.core.state.pins import host_key, pending_pin
from compute_ops.core.state.schema import StateError
from compute_ops.core.unverified_pin import UnverifiedPinError

if TYPE_CHECKING:
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.pin_evidence import PendingPin, PinTarget
    from compute_ops.core.state.pin_files import Reader
    from compute_ops.providers.base.verified_account import VerifiedAccount


def _names_endpoint(owner: WriterLock, target: PinTarget) -> bool:
    """Return whether the slot file is the exact record for the target's endpoint."""
    host, _, port = target.endpoint.rpartition(":")
    with writer_tree(owner) as tree:
        try:
            exact_record(payload_in(tree, target.slot), host, int(port))
        except UnverifiedPinError:
            return False
    return True


def resolve_recording(
    owner: WriterLock,
    proof: VerifiedAccount,
    pending: PendingPin,
    reader: Reader,
    clock: Clock,
) -> PinFile:
    """Record the verified new key, or close the intent with the old state intact.

    The intended key, as the exact record for its endpoint, is recorded. Else the
    slot must hold what it held before (no key, or the recorded old key): its own
    sibling is removed and the intent closed with no new trust. Anything else is
    refused and the intent stays pending.
    """
    target = pending.request.target
    with writer_tree(owner) as tree, snapshot(tree) as db:
        authorize(db, proof, target.instance.provider)
        current = pending_pin(db, target.slot) == pending
        saved = host_key(db, target.slot)
        eligible = pending.request.attempt_id is None and replacing(db, pending) is None
    if not (current and eligible):
        message = "No matching pending host key recording; recheck state"
        raise StateError(message)
    seen = read_pin(owner, target, reader)
    if seen.fingerprint == pending.request.expected_fingerprint and _names_endpoint(
        owner, target
    ):
        return settle_first(owner, proof, pending, reader, clock)
    old = PinFile(target, None) if saved is None else saved.file
    held = read_pin(owner, old.target, reader)
    if held != old:
        message = "The slot holds neither the new key nor what it held; inspect it"
        raise StateError(message)
    discard_leftover(owner, target.slot)
    decision = Decision(current_stamp(owner), proof, clock())
    with committing(owner, target.instance, decision) as db:
        if saved is None:
            settle_pin(db, proof, pending, old, decision.at)
        else:
            abandon_replacement(db, proof, pending, held)
    return held
