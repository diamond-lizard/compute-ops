#!/usr/bin/env python3
# Give a known-hosts path to callers only while the recorded pin proves current.
"""Anything short of an exact, uncontested match is no path and no command."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state import report_recovery as pins
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.pin_evidence import PinTarget
from compute_ops.core.state.pin_reads import read_pin_in, slot_location
from compute_ops.core.state.pin_slots import PinSlotError
from compute_ops.core.state.resources import recorded
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.installation import Installation
    from compute_ops.core.state.pin_files import Reader
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.ssh_target import SshTarget
    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(frozen=True, slots=True)
class PinLookup:
    """One explicitly selected root, the verified owner and the fingerprint reader."""

    root: Path
    proof: VerifiedAccount
    reader: Reader


@dataclass(frozen=True, slots=True)
class PinReading:
    """A pin's diagnosis and its slot path, named only while a matching key is held."""

    diagnosis: pins.PinDiagnosis
    path: Path | None


def slot_of(tree: Installation, instance: ResourceId) -> int | None:
    """Return the recorded instance's pin slot, if it has one."""
    with snapshot(tree) as db:
        found = recorded(db, instance, ResourceKind.INSTANCE)
    return None if found is None else found.slot


def _reading(lookup: PinLookup, want: PinTarget) -> PinReading:
    """Read the file with no grant and no SQL open, then diagnose it against state.

    Any refusal to read the file --- a link, a file others can read, several
    keys, an unreadable fingerprint --- leaves it unread, which never matches.
    The diagnosis and the slot path come from one grant and one snapshot.
    """
    try:
        seen = read_pin_in(lookup.root, want, lookup.reader)
    except PinSlotError:
        seen = None
    with installation(lookup.root) as tree, snapshot(tree) as db:
        found = pins.diagnose(db, lookup.proof, want, seen)
        held = found.state in (pins.PinState.ORDINARY, pins.PinState.CARRIED)
        return PinReading(found, slot_location(tree, want.slot) if held else None)


def pin_reading(lookup: PinLookup, target: SshTarget) -> PinReading:
    """Diagnose the instance's pin at the endpoint the provider reports now.

    Read-only, with no grant held while the fingerprint reader runs. An instance
    without a slot has no evidence at all, which reads as missing.
    """
    with installation(lookup.root) as tree:
        slot = slot_of(tree, target.instance)
    if slot is None:
        return PinReading(pins.MISSING_PIN, None)
    return _reading(lookup, PinTarget(target.instance, slot, target.endpoint))


def saved_reading(lookup: PinLookup, instance: ResourceId) -> PinReading | None:
    """Diagnose the saved key at the endpoint it was saved for, or None if absent."""
    with installation(lookup.root) as tree, snapshot(tree) as db:
        saved = pins.saved_key(db, instance)
    return None if saved is None else _reading(lookup, saved.file.target)


def usable_known_hosts(lookup: PinLookup, target: SshTarget) -> Path | None:
    """Return the validated slot path when the recorded pin proves current.

    The pin must belong to this instance at this endpoint, be settled, match
    the file and have been recorded by this installation. A pin carried forward
    from another installation, as a restore leaves them, is never shown as a
    reusable path. The path is opaque, proven only at the moment of reading, and
    never to be modified by the caller.
    """
    reading = pin_reading(lookup, target)
    return reading.path if reading.diagnosis.state is pins.PinState.ORDINARY else None
