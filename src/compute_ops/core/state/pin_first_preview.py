#!/usr/bin/env python3
# Describe the local facts a host-key recording consent is given against.
"""Read-only: nothing is written and no writer lock is taken."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.bindings import verify_account
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.pin_evidence import PinTarget
from compute_ops.core.state.pin_first_write import (
    CHANGED,
    PENDING,
    classify,
    payload_or_none,
)
from compute_ops.core.state.pin_replace_pending import replacing
from compute_ops.core.state.pins import HostKey, host_key, pending_pin
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.core.state.resources import Resource, recorded
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.slot_agreement import require_own_slot
from compute_ops.core.state.transactions import Stamp, stamp
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.pin_evidence import PendingPin, PinFile
    from compute_ops.core.state.pin_files import Reader
    from compute_ops.core.state.pin_first_write import Wanted
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(frozen=True, slots=True)
class FirstPreview:
    """The exact local facts a consent is given against, from one stamped read."""

    target: PinTarget
    previous: PinFile
    saved: HostKey | None
    before: bytes | None
    seen: Stamp
    resource: Resource
    recovering: bool


@dataclass(frozen=True, slots=True)
class FirstPlan:
    """A preview with the verified key and the exact record that holds it."""

    preview: FirstPreview
    expected: str
    record: bytes


def preview_first(
    root: Path, proof: VerifiedAccount, wanted: Wanted, reader: Reader
) -> FirstPreview:
    """Describe the slot as it stands, only if a key may be recorded there.

    Every fact comes from one stamped read. After the reader has run, the same
    installation and revision must still hold and the slot file be unchanged.
    """
    with installation(root) as tree, snapshot(tree) as db:
        verify_account(db, proof)
        found = recorded(db, wanted.instance, ResourceKind.INSTANCE)
        slot = None if found is None else found.slot
        if found is None or slot is None:
            message = "No recorded instance with a pin slot to record a key for"
            raise StateError(message)
        require_own_slot(db, wanted.instance, slot)
        if pending_pin(db, slot) is not None:
            raise StateError(PENDING)
        saved, before = host_key(db, slot), payload_or_none(tree, slot)
        first, recovering = stamp(db), pending_recovery(db) is not None
    target = PinTarget(wanted.instance, slot, wanted.endpoint)
    previous = classify(root, wanted, target, saved, reader)
    with installation(root) as tree, snapshot(tree) as db:
        verify_account(db, proof)
        if stamp(db) != first or payload_or_none(tree, slot) != before:
            raise StateError(CHANGED)
    return FirstPreview(target, previous, saved, before, first, found, recovering)


def pending_recording(
    root: Path, proof: VerifiedAccount, instance: ResourceId
) -> PendingPin | None:
    """Return the instance's pending first or endpoint-moving write, else None."""
    with installation(root) as tree, snapshot(tree) as db:
        verify_account(db, proof)
        found = recorded(db, instance, ResourceKind.INSTANCE)
        slot = None if found is None else found.slot
        pending = None if slot is None else pending_pin(db, slot)
        if pending is None or pending.request.attempt_id is not None:
            return None
        return None if replacing(db, pending) is not None else pending
