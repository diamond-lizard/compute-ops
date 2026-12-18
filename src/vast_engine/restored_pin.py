#!/usr/bin/env python3
# Judge locally whether a pin carried through a restore may back saved commands.
"""A carried pin, judged against local state and the managed slot file only.

Eligibility fails closed: the saved endpoint must be one literal host and port,
the file must hold exactly one key line naming exactly that endpoint, and the
file must match the recorded fingerprint. The fingerprint reader runs with no
grant held, so the file's bytes are read before and again inside the final
grant, and must be identical; the path is named in that same grant. Nothing
writes and the provider is never contacted. Limits of a command that is later
pasted are stated in ``restored_commands``.
"""

from typing import TYPE_CHECKING

from vast_engine.endpoint_syntax import split_endpoint
from vast_engine.identity import ResourceKind
from vast_engine.known_host_record import exact_record
from vast_engine.private_pin import PLAIN_PATH
from vast_engine.restored_commands import RestoredPin
from vast_engine.ssh_target import SshTarget
from vast_engine.state.database import snapshot
from vast_engine.state.installation import installation
from vast_engine.state.pin_payload import payload_in
from vast_engine.state.pin_reads import read_pin_in, slot_location
from vast_engine.state.pin_slots import PinSlotError
from vast_engine.state.pin_standing import PinUse, pin_standing
from vast_engine.state.pins import host_key
from vast_engine.state.resources import recorded
from vast_engine.state.transactions import stamp
from vast_engine.unverified_pin import UnverifiedPinError

if TYPE_CHECKING:
    from pathlib import Path

    from vast_engine.identity import ResourceId
    from vast_engine.state.pin_evidence import PinFile, PinTarget
    from vast_engine.usable_known_hosts import PinLookup


def _carried_target(lookup: PinLookup, instance: ResourceId) -> PinTarget | None:
    """Return the saved target only if another installation recorded it."""
    with installation(lookup.root) as tree, snapshot(tree) as db:
        found = recorded(db, instance, ResourceKind.INSTANCE)
        slot = None if found is None else found.slot
        saved = None if slot is None else host_key(db, slot)
        if saved is None or saved.issued.installation_id == stamp(db).installation_id:
            return None
        return saved.file.target


def _payload_before(lookup: PinLookup, slot: int) -> bytes:
    """Read the file's bytes in a grant of their own, before the reader runs."""
    with installation(lookup.root) as tree:
        return payload_in(tree, slot)


def _matching_path(
    lookup: PinLookup, want: PinTarget, seen: PinFile, before: bytes
) -> Path | None:
    with installation(lookup.root) as tree, snapshot(tree) as db:
        standing = pin_standing(db, lookup.proof, want, seen)
        if standing.use is not PinUse.CARRIED or payload_in(tree, want.slot) != before:
            return None
        exact_record(before, *split_endpoint(want.endpoint))
        return slot_location(tree, want.slot)


def restored_pin(
    lookup: PinLookup, instance: ResourceId, private_key_path: Path
) -> RestoredPin | None:
    """Return the restored pin for ``instance`` if it is eligible, else None.

    Ordinary pins, absent or pending ones, an unreadable or several-key file,
    bytes that changed around the fingerprint read, a key that no longer
    matches its record and any ambiguous saved endpoint all give None.
    """
    want = _carried_target(lookup, instance)
    if want is None or want.instance != instance:
        return None
    try:
        host, port = split_endpoint(want.endpoint)
        before = _payload_before(lookup, want.slot)
        seen = read_pin_in(lookup.root, want, lookup.reader)
        path = _matching_path(lookup, want, seen, before)
    except PinSlotError, UnverifiedPinError:
        return None
    if path is None or not PLAIN_PATH.fullmatch(str(path)):
        return None
    return RestoredPin(SshTarget(instance, host, port, private_key_path), path)
