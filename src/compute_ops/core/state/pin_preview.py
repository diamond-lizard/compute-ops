#!/usr/bin/env python3
# Describe the recorded host key a replacement consent is given against.
"""Read-only: no writer is taken and nothing is changed."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.pin_evidence import PinTarget
from compute_ops.core.state.pin_payload import payload_in
from compute_ops.core.state.pin_reads import read_pin_in
from compute_ops.core.state.pins import HostKey, host_key, usable_pin
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.core.state.resources import recorded
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.slot_agreement import require_own_slot
from compute_ops.core.state.transactions import Stamp, stamp
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.pin_files import Reader
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(frozen=True, slots=True)
class Preview:
    """The exact local facts a consent is given against.

    ``recovering`` says whether a restoration recovery was active when the
    facts were read; the consent text must disclose it and a change refuses.
    """

    target: PinTarget
    saved: HostKey
    before: bytes
    seen: Stamp
    recovering: bool


def preview_replacement(
    root: Path,
    proof: VerifiedAccount,
    instance: ResourceId,
    endpoint: str,
    reader: Reader,
) -> Preview:
    """Describe the recorded key only if it is current for this exact endpoint."""
    with installation(root) as tree, snapshot(tree) as db:
        found = recorded(db, instance, ResourceKind.INSTANCE)
        if found is not None and found.slot is not None:
            require_own_slot(db, instance, found.slot)
    if found is None or found.slot is None:
        message = "No recorded instance with a host key to replace"
        raise StateError(message)
    target = PinTarget(instance, found.slot, endpoint)
    with installation(root) as tree:
        before = payload_in(tree, target.slot)
    observed = read_pin_in(root, target, reader)
    with installation(root) as tree, snapshot(tree) as db:
        saved = host_key(db, target.slot)
        current = usable_pin(db, proof, target, observed)
        if saved is None or not current or payload_in(tree, target.slot) != before:
            message = "The recorded key is not current for this instance and endpoint"
            raise StateError(message)
        recovering = pending_recovery(db) is not None
        return Preview(target, saved, before, stamp(db), recovering=recovering)


@dataclass(frozen=True, slots=True)
class Replacement:
    """A preview with the verified new key and the exact record that holds it."""

    preview: Preview
    new: str
    record: bytes
