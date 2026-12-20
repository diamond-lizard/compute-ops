#!/usr/bin/env python3
# Give a known-hosts path to callers only while the recorded pin proves current.
"""Anything short of an exact, uncontested match is no path and no command."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.pin_evidence import PinTarget
from compute_ops.core.state.pin_reads import read_pin_in, slot_location
from compute_ops.core.state.pin_slots import PinSlotError
from compute_ops.core.state.pin_standing import PinUse, pin_standing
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


def slot_of(tree: Installation, instance: ResourceId) -> int | None:
    """Return the recorded instance's pin slot, if it has one."""
    with snapshot(tree) as db:
        found = recorded(db, instance, ResourceKind.INSTANCE)
    return None if found is None else found.slot


def _current(lookup: PinLookup, want: PinTarget) -> Path | None:
    """Read the file with no grant and no SQL open, then judge it against state.

    Any refusal to read the file --- a link, a file others can read, several
    keys, an unreadable fingerprint --- means the pin is not usable. The
    ordinary verdict and the slot path come from one grant and one snapshot, so
    a path is never named on the strength of another installation's verdict.
    """
    try:
        seen = read_pin_in(lookup.root, want, lookup.reader)
    except PinSlotError:
        return None
    with installation(lookup.root) as tree, snapshot(tree) as db:
        if pin_standing(db, lookup.proof, want, seen).use is not PinUse.ORDINARY:
            return None
        return slot_location(tree, want.slot)


def usable_known_hosts(lookup: PinLookup, target: SshTarget) -> Path | None:
    """Return the validated slot path when the recorded pin proves current.

    Read-only: short shared installation grants, never the writer lock, so it
    works while a rental or another process holds the writer. No grant is held
    while the fingerprint reader runs. The pin must belong to this instance at
    this endpoint, be settled rather than pending, and match what the file
    really holds. An unreadable file, one with several keys, a missing record
    or a pin for an old endpoint all give None, and so does a pin carried
    forward from another installation, as a restore leaves them: it is never
    shown as a reusable path, only checked at the moment of use. The path is a
    display value proven current only at the moment of reading; it is opaque
    and is never to be modified by the caller.
    """
    with installation(lookup.root) as tree:
        slot = slot_of(tree, target.instance)
    if slot is None:
        return None
    return _current(lookup, PinTarget(target.instance, slot, target.endpoint))
