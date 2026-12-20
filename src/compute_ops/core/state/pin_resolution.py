#!/usr/bin/env python3
# Finish or cancel an interrupted key replacement from exact local evidence.
"""Never opens a new intent: only the verified old or new key resolves it."""

from typing import TYPE_CHECKING

from compute_ops.core.state.attempts import authorize
from compute_ops.core.state.bindings import verify_account
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.operation_write import Decision
from compute_ops.core.state.pin_files import read_pin
from compute_ops.core.state.pin_paths import writer_tree
from compute_ops.core.state.pin_replace import cancel_replacement
from compute_ops.core.state.pin_replace_gate import (
    Clock,
    committing,
    current_stamp,
    settle_new,
)
from compute_ops.core.state.pin_replace_pending import replacing
from compute_ops.core.state.pin_replace_sibling import discard_leftover
from compute_ops.core.state.pins import pending_pin
from compute_ops.core.state.resources import recorded
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.pin_evidence import PendingPin, PinFile
    from compute_ops.core.state.pin_files import Reader
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.verified_account import VerifiedAccount


def pending_replacement(
    root: Path, proof: VerifiedAccount, instance: ResourceId
) -> PendingPin | None:
    """Return the instance's pending key replacement; None for anything else."""
    with installation(root) as tree, snapshot(tree) as db:
        verify_account(db, proof)
        found = recorded(db, instance, ResourceKind.INSTANCE)
        if found is None or found.slot is None:
            return None
        pending = pending_pin(db, found.slot)
        if pending is None or replacing(db, pending) is None:
            return None
        return pending


def resolve_replacement(
    owner: WriterLock,
    proof: VerifiedAccount,
    pending: PendingPin,
    reader: Reader,
    clock: Clock,
) -> PinFile:
    """Settle on the verified new key, or cancel on the verified old one.

    The pending intent must still be exactly ``pending``. A slot file holding
    any other key, none, or several is refused and nothing is changed. A
    cancellation removes only this slot's own replacement sibling, after the
    old key is verified and before the intent is closed; if the removal, its
    sync or the closing commit fails, the sibling may be gone but the intent
    stays pending and resolving can be repeated.
    """
    target = pending.request.target
    observed = read_pin(owner, target, reader)
    with writer_tree(owner) as tree, snapshot(tree) as db:
        authorize(db, proof, target.instance.provider)
        current = pending_pin(db, target.slot) == pending
        old = replacing(db, pending) if current else None
    if old is None:
        message = "No matching pending key replacement; recheck state"
        raise StateError(message)
    if observed.fingerprint == pending.request.expected_fingerprint:
        return settle_new(owner, proof, pending, reader, clock)
    if observed != old.file:
        message = "The slot file holds neither the old nor the new key; inspect it"
        raise StateError(message)
    discard_leftover(owner, target.slot)
    at = clock()
    decision = Decision(current_stamp(owner), proof, at)
    with committing(owner, target.instance, decision) as db:
        cancel_replacement(db, proof, pending, observed)
    return observed
