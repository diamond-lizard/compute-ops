#!/usr/bin/env python3
# Judge locally whether a pin carried through a restore may back saved commands.
"""A carried pin, judged against local state and the managed slot file only.

Eligibility fails closed: the saved endpoint must be one literal host and port,
the file must hold exactly one key line naming exactly that endpoint, and the
fingerprint reader must report the recorded fingerprint. The file's bytes
must match before and after the reader runs; this comparison does not freeze
the file or detect a temporary change between reads. The final grant checks
the file and names its path. No state is written or provider contacted.
"""

from typing import TYPE_CHECKING

from compute_ops.core.endpoint_syntax import split_endpoint
from compute_ops.core.known_host_record import exact_record
from compute_ops.core.private_pin import PLAIN_PATH
from compute_ops.core.restored_commands import RestoredPin
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.pin_payload import payload_in
from compute_ops.core.state.pin_reads import read_pin_in, slot_location
from compute_ops.core.state.pin_slots import PinSlotError
from compute_ops.core.state.pin_standing import PinUse, pin_standing
from compute_ops.core.state.pins import host_key
from compute_ops.core.state.resources import recorded
from compute_ops.core.state.transactions import stamp
from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.ssh_target import SshTarget

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.pin_evidence import PinFile, PinTarget
    from compute_ops.core.usable_known_hosts import PinLookup
    from compute_ops.providers.base.identity import ResourceId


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
    unequal bytes before and after the fingerprint read, a mismatched
    fingerprint and any ambiguous saved endpoint all give None.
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
