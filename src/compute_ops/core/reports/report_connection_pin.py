#!/usr/bin/env python3
# Judge one recorded pin for a report without writing or contacting anything.
"""Name a known-hosts path only for an ordinary pin whose file names the endpoint."""

from pathlib import Path
from typing import TYPE_CHECKING

from compute_ops.core.known_host_record import exact_record
from compute_ops.core.openssh_options import HostKeyTrust, connection_options
from compute_ops.core.state.installation import installation
from compute_ops.core.state.pin_path_rules import require_plain_path
from compute_ops.core.state.pin_payload import payload_in
from compute_ops.core.state.pin_slots import PinSlotError
from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.core.usable_known_hosts import slot_of, usable_known_hosts

if TYPE_CHECKING:
    from compute_ops.core.usable_known_hosts import PinLookup
    from compute_ops.providers.base.ssh_target import SshTarget

# Stands in for the known-hosts path so only host, port, user and key are judged.
_PLACEHOLDER = Path("/known-hosts")


def spellable(target: SshTarget) -> bool:
    """Return whether strict options can be built for this host, port and user.

    The key is one ``-i`` operand, so a path holding spaces is fine.
    """
    try:
        connection_options(target, _PLACEHOLDER, HostKeyTrust.PINNED)
    except PinSlotError, UnverifiedPinError:
        return False
    return True


def _saved_bytes(lookup: PinLookup, target: SshTarget) -> bytes:
    """Read the instance's slot file in one grant, with no SQL open."""
    with installation(lookup.root) as tree:
        slot = slot_of(tree, target.instance)
        if slot is None:
            message = "The instance has no pin slot"
            raise PinSlotError(message)
        return payload_in(tree, slot)


def recorded_path(lookup: PinLookup, target: SshTarget) -> Path | None:
    """Return the ordinary pin's path only if its file names this exact endpoint.

    The bytes must be the same before and after the state layer's own proof, so
    a file swapped meanwhile is not a recorded key. Read-only.
    """
    try:
        before = _saved_bytes(lookup, target)
        exact_record(before, target.host, target.port)
        path = usable_known_hosts(lookup, target)
        if path is None:
            return None
        require_plain_path(str(path), PinSlotError)
        unchanged = _saved_bytes(lookup, target) == before
    except PinSlotError, UnverifiedPinError:
        return None
    return path if unchanged else None
