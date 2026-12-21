#!/usr/bin/env python3
# Describe how to reach one owned, recorded instance without running anything.
"""Report the structured SSH facts of an instance whose pin is proven current.

The target is built only from provider-reported coordinates and the operator's
explicit key. A host key is called recorded only when the saved pin is ordinary,
settled, current and its file names exactly the reported host and port.
Anything else gives no options, path or reach command, only a record hint.
"""

import shlex
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.openssh_options import (
    SSH_COMMAND,
    HostKeyTrust,
    connection_options,
)
from compute_ops.core.reports.report_connection_pin import recorded_path, spellable

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.tool_identity import ToolIdentity
    from compute_ops.core.usable_known_hosts import PinLookup
    from compute_ops.providers.base.endpoint_kind import EndpointKind
    from compute_ops.providers.base.provider_inventory import InstanceInfo
    from compute_ops.providers.base.ssh_target import SshTarget

RECORD_VERB = "record-host-key"


@dataclass(frozen=True, slots=True, kw_only=True)
class ReportConnection:
    """Provider-reported coordinates and the proven state of the pinned host key."""

    destination: str
    options: tuple[str, ...] | None
    host: str
    port: int
    user: str
    identity_file: Path
    known_hosts: Path | None
    host_key_recorded: bool
    kind: EndpointKind
    file_transfer: bool
    reach: str | None
    record_command: str | None


def _record_hint(target: SshTarget, tool: ToolIdentity) -> str:
    """Quote the action that would record the key; nothing is run or implied."""
    ref = f"{target.instance.provider}:{target.instance.native_id}"
    return shlex.join([tool.command_name, RECORD_VERB, ref])


def _usable(target: SshTarget, path: Path) -> tuple[tuple[str, ...], str]:
    """Return the strict options and the one-line reach command for a proven pin."""
    options = connection_options(target, path, HostKeyTrust.PINNED)
    return tuple(options), shlex.join((SSH_COMMAND, *options, target.destination))


def connect(
    row: InstanceInfo, key: Path, lookup: PinLookup, tool: ToolIdentity
) -> ReportConnection | None:
    """Describe the connection of one owned, recorded instance, or None.

    Only the caller's proven ownership licenses the lookup. No endpoint, or one
    strict ssh cannot spell without ambiguity, gives None. Read-only.
    """
    if row.endpoint is None:
        return None
    target = row.endpoint.with_key(row.ref, key)
    if not spellable(target):
        return None
    path = recorded_path(lookup, target)
    options, reach = (None, None) if path is None else _usable(target, path)
    return ReportConnection(
        destination=target.destination,
        options=options,
        host=target.host,
        port=target.port,
        user=target.user,
        identity_file=key,
        known_hosts=path,
        host_key_recorded=path is not None,
        kind=row.endpoint.kind,
        file_transfer=row.endpoint.file_transfer,
        reach=reach,
        record_command=None if path else _record_hint(target, tool),
    )
