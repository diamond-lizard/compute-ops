#!/usr/bin/env python3
# Build a restored pin's saved endpoint from verified state, files and the listing.
"""A carried pin is eligible only while its file is the exact, unchanged record."""

from typing import TYPE_CHECKING

from compute_ops.core.endpoint_syntax import split_endpoint
from compute_ops.core.reports.report_connection_pin import (
    payload_of,
    proves_record,
    strict_command,
)
from compute_ops.core.reports.report_saved_pin import Assignment, SavedEndpoint
from compute_ops.core.state.report_recovery import PinState
from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.core.usable_known_hosts import saved_reading
from compute_ops.providers.base.ssh_target import SshTarget

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.pins import HostKey
    from compute_ops.core.usable_known_hosts import PinLookup, PinReading
    from compute_ops.providers.base.provider_inventory import InstanceInfo, SshEndpoint

type Login = tuple[str | None, tuple[str, ...] | None, str | None]


def _held(reading: PinReading | None) -> tuple[HostKey, Path] | None:
    """Return the saved key and slot path of a carried pin that matches its file."""
    if reading is None or reading.diagnosis.state is not PinState.CARRIED:
        return None
    saved, path = reading.diagnosis.saved, reading.path
    return None if saved is None or path is None else (saved, path)


def _compare(
    seen: SshEndpoint | None, host: str, port: int
) -> tuple[Assignment, str | None]:
    """Label the live assignment; none reported means it is unverified."""
    if seen is None:
        return Assignment.UNVERIFIED, None
    if (seen.host, seen.port) == (host, port):
        return Assignment.MATCHES, None
    return Assignment.CHANGED, f"{seen.host}:{seen.port}"


def _login(
    row: InstanceInfo, key: Path, endpoint: tuple[str, int], path: Path
) -> Login:
    """Take the user from the listed endpoint; with none there is no command."""
    seen = row.endpoint
    if seen is None:
        return None, None, None
    command = strict_command(SshTarget(row.ref, *endpoint, key, seen.user), path)
    options, reach = (None, None) if command is None else command
    return seen.user, options, reach


def saved_endpoint(
    row: InstanceInfo, key: Path, lookup: PinLookup
) -> SavedEndpoint | None:
    """Describe a carried pin on its own saved address, or None if not eligible.

    The slot file must be a private, unchanged, exact record of the saved key
    for the saved endpoint, proven by the same byte check as ordinary reach.
    Read-only; no provider is contacted and nothing is trusted or rewritten.
    """
    before = payload_of(lookup, row.ref)
    held = _held(saved_reading(lookup, row.ref))
    if held is None:
        return None
    saved, path = held
    fingerprint = saved.file.fingerprint
    if fingerprint is None:
        return None
    try:
        host, port = split_endpoint(saved.file.target.endpoint)
    except UnverifiedPinError:
        return None
    if not proves_record(lookup, row.ref, before, (host, port), path):
        return None
    assignment, live = _compare(row.endpoint, host, port)
    user, options, reach = _login(row, key, (host, port), path)
    return SavedEndpoint(
        host=host,
        port=port,
        fingerprint=fingerprint,
        source=saved.source,
        assignment=assignment,
        live=live,
        user=user,
        known_hosts=path,
        options=options,
        reach=reach,
    )
