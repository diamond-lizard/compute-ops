#!/usr/bin/env python3
# Decide whether a verified key may be written to a slot, and tell conflicts apart.
"""A missing key is told from a recorded, unrecorded or other-endpoint key."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.pin_paths import pinned_hosts
from compute_ops.core.state.pin_payload import payload_in
from compute_ops.core.state.pin_reads import read_pin_in
from compute_ops.core.state.pin_slots import slot_name
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.installation import Installation
    from compute_ops.core.state.pin_evidence import PinFile, PinTarget
    from compute_ops.core.state.pin_files import Reader
    from compute_ops.core.state.pins import HostKey
    from compute_ops.providers.base.identity import ResourceId

PENDING = "A pin write is pending for this instance; resolve it first"
NO_OLD_KEY = "No key is recorded here to replace; omit the replaced fingerprint"
UNRECORDED = "The slot holds a key file nobody recorded; inspect it, trust nothing"
ALREADY = "This exact key is already recorded for the endpoint; nothing to record"
CONFLICT = "A different key is recorded for this endpoint; replace it explicitly"
OTHER = "The recorded key belongs to another endpoint; name its fingerprint to move it"
MOVED = "The recorded key file is not as recorded; inspect it, nothing was changed"
CHANGED = "The pin state changed while it was read; nothing was recorded"


@dataclass(frozen=True, slots=True)
class Wanted:
    """The instance, its endpoint now, the verified key and any key it replaces."""

    instance: ResourceId
    endpoint: str
    expected: str
    replaces: str | None = None


def payload_or_none(tree: Installation, slot: int) -> bytes | None:
    """Return the slot file's bytes, or None when there is no file."""
    with pinned_hosts(tree) as hosts:
        if hosts.lookup(slot_name(slot)) is None:
            return None
    return payload_in(tree, slot)


def classify(
    root: Path, wanted: Wanted, target: PinTarget, saved: HostKey | None, reader: Reader
) -> PinFile:
    """Return what the slot must hold now, or refuse every conflict.

    No record and no key in the file: the key may be recorded. A key file nobody
    recorded, the same endpoint already recorded, or a record for another
    endpoint the operator did not name by fingerprint all refuse.
    """
    if saved is None:
        if wanted.replaces is not None:
            raise StateError(NO_OLD_KEY)
        observed = read_pin_in(root, target, reader)
        if observed.fingerprint is not None:
            raise StateError(UNRECORDED)
        return observed
    old = saved.file
    same = old.target == target
    if same and old.fingerprint == wanted.expected:
        raise StateError(ALREADY)
    if wanted.replaces != old.fingerprint:
        if same:
            raise StateError(CONFLICT)
        message = f"{OTHER} ({old.target.endpoint}: {old.fingerprint})"
        raise StateError(message)
    if read_pin_in(root, old.target, reader) != old:
        raise StateError(MOVED)
    return old
