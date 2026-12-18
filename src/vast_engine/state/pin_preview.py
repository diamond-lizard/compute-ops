#!/usr/bin/env python3
# Describe the recorded host key a replacement consent is given against.
"""Read-only: no writer is taken and nothing is changed."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from vast_engine.identity import ResourceKind
from vast_engine.state.database import snapshot
from vast_engine.state.installation import installation
from vast_engine.state.pin_evidence import PinTarget
from vast_engine.state.pin_payload import payload_in
from vast_engine.state.pin_reads import read_pin_in
from vast_engine.state.pins import HostKey, host_key, usable_pin
from vast_engine.state.recovery import pending_recovery
from vast_engine.state.resources import recorded
from vast_engine.state.schema import StateError
from vast_engine.state.transactions import Stamp, stamp

if TYPE_CHECKING:
    from pathlib import Path

    from vast_engine.identity import ResourceId
    from vast_engine.state.bindings import VerifiedAccount
    from vast_engine.state.pin_files import Reader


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
