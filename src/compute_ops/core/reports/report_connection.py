#!/usr/bin/env python3
# Describe how to reach one owned, recorded instance without running anything.
"""Report the structured SSH facts of an instance whose pin is proven current.

The target is built only from provider-reported coordinates and the operator's
explicit key. A host key is called recorded only when the saved pin is ordinary,
settled, current and its file names exactly the reported host and port.
Anything else gives no options, path or reach command. Only a missing pin gets
a record hint; pending, conflicting or carried evidence never invites a first key.
"""

import shlex
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.reports.report_connection_pin import (
    pin_view,
    spellable,
    strict_command,
)
from compute_ops.core.state.report_recovery import PinState

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.reports.report_pin_evidence import PinView
    from compute_ops.core.tool_identity import ToolIdentity
    from compute_ops.core.usable_known_hosts import PinLookup
    from compute_ops.providers.base.endpoint_kind import EndpointKind
    from compute_ops.providers.base.provider_inventory import InstanceInfo
    from compute_ops.providers.base.ssh_target import SshTarget

RECORD_VERB = "record-host-key"


@dataclass(frozen=True, slots=True, kw_only=True)
class ReportConnection:
    """Provider-reported coordinates and the proven state of the pinned host key.

    ``pin`` is the diagnosis of the recorded evidence at the reported endpoint,
    None when no pin was judged.
    """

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
    pin: PinView | None = None


def _record_hint(target: SshTarget, tool: ToolIdentity) -> str:
    """Quote the action that would record the key; nothing is run or implied."""
    ref = f"{target.instance.provider}:{target.instance.native_id}"
    return shlex.join([tool.command_name, RECORD_VERB, ref])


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
    view = pin_view(lookup, target)
    path = view.path if view.state is PinState.ORDINARY else None
    command = None if path is None else strict_command(target, path)
    options, reach = (None, None) if command is None else command
    missing = view.state is PinState.MISSING
    return ReportConnection(
        destination=target.destination,
        options=options,
        host=target.host,
        port=target.port,
        user=target.user,
        identity_file=key,
        known_hosts=None if command is None else path,
        host_key_recorded=command is not None,
        kind=row.endpoint.kind,
        file_transfer=row.endpoint.file_transfer,
        reach=reach,
        record_command=_record_hint(target, tool) if missing else None,
        pin=view,
    )
