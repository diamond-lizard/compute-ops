#!/usr/bin/env python3
# Judge one recorded pin for a report without writing or contacting anything.
"""Name a known-hosts path only for a pin whose file names the exact endpoint."""

import shlex
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

from compute_ops.core.known_host_record import exact_record
from compute_ops.core.openssh_options import (
    SSH_COMMAND,
    HostKeyTrust,
    connection_options,
)
from compute_ops.core.reports.report_pin_evidence import view_of
from compute_ops.core.state.installation import installation
from compute_ops.core.state.pin_path_rules import require_plain_path
from compute_ops.core.state.pin_payload import payload_in
from compute_ops.core.state.pin_slots import PinSlotError
from compute_ops.core.state.report_recovery import PinState
from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.core.usable_known_hosts import pin_reading, slot_of

if TYPE_CHECKING:
    from compute_ops.core.reports.report_pin_evidence import PinView
    from compute_ops.core.usable_known_hosts import PinLookup
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.ssh_target import SshTarget

# Stands in for the known-hosts path so only host, port, user and key are judged.
_PLACEHOLDER = Path("/known-hosts")


def strict_command(target: SshTarget, path: Path) -> tuple[tuple[str, ...], str] | None:
    """Return the strict options and one-line reach command, or None if unspellable.

    The key is one ``-i`` operand, so a path holding spaces is fine. Nothing runs.
    """
    try:
        options = connection_options(target, path, HostKeyTrust.PINNED)
    except PinSlotError, UnverifiedPinError:
        return None
    return tuple(options), shlex.join((SSH_COMMAND, *options, target.destination))


def spellable(target: SshTarget) -> bool:
    """Return whether strict options can be built for this host, port and user."""
    return strict_command(target, _PLACEHOLDER) is not None


def payload_of(lookup: PinLookup, instance: ResourceId) -> bytes | None:
    """Read the instance's slot file in one grant with no SQL held; None if unsafe."""
    try:
        with installation(lookup.root) as tree:
            slot = slot_of(tree, instance)
            return None if slot is None else payload_in(tree, slot)
    except PinSlotError:
        return None


def proves_record(
    lookup: PinLookup,
    instance: ResourceId,
    before: bytes | None,
    endpoint: tuple[str, int],
    path: Path,
) -> bool:
    """Whether the file named exactly this endpoint, unchanged across the proof.

    ``before`` was read ahead of the state judgement; the same bytes must
    still be there afterwards, so a file swapped meanwhile proves nothing.
    """
    if before is None:
        return False
    try:
        exact_record(before, *endpoint)
        require_plain_path(str(path), PinSlotError)
    except PinSlotError, UnverifiedPinError:
        return False
    return payload_of(lookup, instance) == before


def pin_view(lookup: PinLookup, target: SshTarget) -> PinView:
    """Judge the instance's pin at the provider's endpoint, proving the bytes.

    A pin that matches its record but whose file fails the byte proof is a
    conflict, never a usable key. Read-only.
    """
    before = payload_of(lookup, target.instance)
    reading = pin_reading(lookup, target)
    found, path = reading.diagnosis, reading.path
    host = (target.host, target.port)
    if path is None or proves_record(lookup, target.instance, before, host, path):
        return view_of(found, path)
    return view_of(replace(found, state=PinState.CONFLICT), None)
