#!/usr/bin/env python3
# Imported by compute_ops.cli.blacklist_run to word what the commands print.
"""Stored text is escaped, so that it cannot break a line or steer a terminal."""

import json
from typing import TYPE_CHECKING, Final

from compute_ops.cli.restore_preview_text import moment
from compute_ops.core.markdown_table import markdown_table
from compute_ops.core.reports.report_text import line_safe, safe_row

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.maintenance import (
        Addition,
        BlacklistEntry,
        BlacklistListing,
        Machine,
    )

HEADINGS: Final = (
    "provider",
    "machine",
    "added (UTC)",
    "added by",
    "reason",
    "instance",
    "provider message",
)


def named(machine: Machine) -> str:
    """Name one provider's machine."""
    return f"{line_safe(machine.provider)} machine {machine.machine_id}"


def entry_lines(done: Addition) -> str:
    """Say what was added, or show the entry that was left as it was."""
    entry = done.entry
    reason = f"Reason: {line_safe(entry.reason)}"
    if done.added:
        return f"Added {named(entry.machine)} to the blacklist.\n{reason}"
    name = named(entry.machine)
    head = f"{name} is already on the blacklist; its entry is unchanged."
    return f"{head}\nAdded: {moment(entry.added_at)} by {entry.added_by}\n{reason}"


def _record(entry: BlacklistEntry) -> dict[str, object]:
    report = entry.report
    return {
        "provider": entry.machine.provider,
        "machine_id": entry.machine.machine_id,
        "added_at": moment(entry.added_at),
        "added_by": entry.added_by.value,
        "reason": entry.reason,
        "instance_id": None if report is None else report.instance_id,
        "provider_message": None if report is None else report.provider_message,
    }


def as_document(found: BlacklistListing) -> str:
    """Return one JSON object; JSON escaping leaves only printable ASCII."""
    document = {
        "records": found.has_records,
        "entries": [_record(entry) for entry in found.entries],
        "left_out": found.left_out,
    }
    return json.dumps(document, indent=2)


def as_table(found: BlacklistListing, root: Path, *, filtered: bool) -> str:
    """Return the table, or why there is none, and how many were filtered out."""
    if not found.has_records:
        return f"There are no records at {line_safe(root)} yet, so none is listed."
    if found.entries:
        rows = [safe_row(*_record(entry).values()) for entry in found.entries]
        shown = markdown_table(HEADINGS, rows)
    elif found.left_out:
        shown = "No entry fits the filters."
    else:
        shown = "No machine is on the blacklist."
    return f"{shown}\nLeft out by the filters: {found.left_out}" if filtered else shown
