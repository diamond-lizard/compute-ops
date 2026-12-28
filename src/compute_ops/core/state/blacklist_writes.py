#!/usr/bin/env python3
# Import to add a machine to the blacklist or to remove one.
"""The caller owns the transaction. Reason and message are bounded, not the ID."""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from compute_ops.core.ssh_wording import bounded_line, shown_line
from compute_ops.core.state.blacklist_reads import listed
from compute_ops.core.state.blacklist_types import BlacklistEntry, ProgramReport

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.blacklist_types import Machine


@dataclass(frozen=True, slots=True)
class Addition:
    """The entry now on the list, and whether this call put it there."""

    entry: BlacklistEntry
    added: bool


def columns(
    entry: BlacklistEntry,
) -> tuple[str, int, int, str, str, str | None, str | None]:
    """Return the values of the stored row, in the order of the table."""
    report = entry.report
    return (
        entry.machine.provider,
        entry.machine.machine_id,
        entry.added_at,
        entry.added_by.value,
        entry.reason,
        None if report is None else report.instance_id,
        None if report is None else report.provider_message,
    )


def bounded(entry: BlacklistEntry) -> BlacklistEntry:
    """Bound the reason and message to one printable line; mask only the message.

    The instance ID is kept as given.
    """
    report = entry.report
    if report is not None:
        said = shown_line(report.provider_message)
        report = ProgramReport(report.instance_id, said)
    return replace(entry, reason=bounded_line(entry.reason), report=report)


def insert_bounded(db: sqlite3.Connection, entry: BlacklistEntry) -> None:
    """Store an entry as it is; its text must be bounded and the machine unlisted."""
    db.execute(
        "INSERT INTO blacklist (provider, machine_id, added_at, added_by, reason, "
        "instance_id, provider_message) VALUES (?, ?, ?, ?, ?, ?, ?)",
        columns(entry),
    )


def add_to_blacklist(db: sqlite3.Connection, entry: BlacklistEntry) -> Addition:
    """List the machine; a machine already listed keeps its entry unchanged.

    The returned entry holds the text as stored.
    """
    existing = listed(db, entry.machine)
    if existing is not None:
        return Addition(existing, added=False)
    stored = bounded(entry)
    insert_bounded(db, stored)
    return Addition(stored, added=True)


def remove_from_blacklist(db: sqlite3.Connection, machine: Machine) -> bool:
    """Remove the machine's entry; False says that it was not listed."""
    removed = db.execute(
        "DELETE FROM blacklist WHERE provider = ? AND machine_id = ?",
        (machine.provider, machine.machine_id),
    )
    return removed.rowcount == 1
