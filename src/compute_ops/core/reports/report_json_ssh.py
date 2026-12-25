#!/usr/bin/env python3
# Turn one row's connection facts into its JSON object.
"""Without a connection the object is null; unproven parts of one stay null."""

from typing import TYPE_CHECKING

from compute_ops.core.reports.report_pin_origin import pin_object

if TYPE_CHECKING:
    from compute_ops.core.reports.report_connection import ReportConnection


def ssh_object(link: ReportConnection | None) -> dict[str, object] | None:
    """Return the connection as JSON, or null without one."""
    if link is None:
        return None
    return {
        "destination": link.destination,
        "options": None if link.options is None else list(link.options),
        "host": link.host,
        "port": link.port,
        "user": link.user,
        "identity_file": str(link.identity_file),
        "known_hosts": None if link.known_hosts is None else str(link.known_hosts),
        "host_key_recorded": link.host_key_recorded,
        "kind": link.kind.value,
        "file_transfer": link.file_transfer,
        "record_command": link.record_command,
        "pin": pin_object(link.pin),
    }
