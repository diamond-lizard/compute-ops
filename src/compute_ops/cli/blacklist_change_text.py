#!/usr/bin/env python3
# Imported by compute_ops.cli.blacklist_run to word what add and remove did.
"""One machine is named; several are counted and left for list to show."""

from typing import TYPE_CHECKING

from compute_ops.cli.restore_preview_text import moment
from compute_ops.core.reports.report_text import line_safe

if TYPE_CHECKING:
    from compute_ops.maintenance import Addition, MachineIds


def _named(provider: str, machine_id: int) -> str:
    """Name one provider's machine."""
    return f"{line_safe(provider)} machine {machine_id}"


def _counted(provider: str, count: int) -> str:
    """Say how many of a provider's machines there are."""
    noun = "machine" if count == 1 else "machines"
    return f"{count:,} {line_safe(provider)} {noun}"


def _one_added(done: Addition) -> str:
    """Say what was added, or show the entry that was left as it was."""
    [entry] = done.added or done.already_listed
    reason = f"Reason: {line_safe(entry.reason)}"
    name = _named(entry.machine.provider, entry.machine.machine_id)
    if done.added:
        return f"Added {name} to the blacklist.\n{reason}"
    head = f"{name} is already on the blacklist; its entry is unchanged."
    return f"{head}\nAdded: {moment(entry.added_at)} by {entry.added_by}\n{reason}"


def _several_added(done: Addition) -> str:
    """Count what was added and what was there before."""
    added, kept = len(done.added), len(done.already_listed)
    if not added:
        provider = done.already_listed[0].machine.provider
        return (
            f"All {_counted(provider, kept)} are already on the blacklist; "
            "their entries are unchanged."
        )
    first = done.added[0]
    lines = [
        f"Added {_counted(first.machine.provider, added)} to the blacklist.",
        f"Reason: {line_safe(first.reason)}",
    ]
    if kept == 1:
        lines.append("1 was already on it; its entry is unchanged.")
    elif kept:
        lines.append(f"{kept:,} were already on it; their entries are unchanged.")
    return "\n".join(lines)


def addition_lines(done: Addition) -> str:
    """Say what an add did."""
    one = len(done.added) + len(done.already_listed) == 1
    return _one_added(done) if one else _several_added(done)


def removal_lines(provider: str, machine_ids: MachineIds, removed: int) -> str:
    """Say what was removed, where at least one machine was listed."""
    asked = machine_ids.count
    if asked == 1:
        name = _named(provider, machine_ids.ranges[0][0])
        return f"Removed {name} from the blacklist."
    said = f"Removed {_counted(provider, removed)} from the blacklist."
    missing = asked - removed
    if not missing:
        return said
    verb = "was" if missing == 1 else "were"
    return f"{said}\n{missing:,} {verb} not on it."


def none_listed(provider: str, machine_ids: MachineIds) -> str:
    """Say that a remove found nothing to remove."""
    asked = machine_ids.count
    if asked == 1:
        name = _named(provider, machine_ids.ranges[0][0])
        return f"{name} is not on the blacklist; nothing was changed."
    counted = _counted(provider, asked)
    return f"None of the {counted} is on the blacklist; nothing was changed."
