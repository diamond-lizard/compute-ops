#!/usr/bin/env python3
# Import through compute_ops.maintenance to read the machine blacklist.
"""A read takes no writer lock and creates nothing where there are no records."""

import sqlite3
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.blacklist_reads import blacklist
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.installation_probe import inspect_installation
from compute_ops.core.state.layout import Status
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.state_root import real_root

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.blacklist_types import BlacklistEntry
    from compute_ops.core.state.machine_ids import MachineIds


@dataclass(frozen=True, slots=True)
class BlacklistListing:
    """The entries that fit the filters, and how many others the filters left out.

    ``has_records`` is False where the state directory holds no records yet.
    """

    entries: tuple[BlacklistEntry, ...] = ()
    left_out: int = 0
    has_records: bool = True


def published_root(root: Path) -> Path | None:
    """Return where existing records really are, or None where there are none.

    Damaged, lost and interrupted records are not absence: they are never
    reported as None. Nothing is created.
    """
    path = real_root(root)
    status = inspect_installation(path).layout.status
    return None if status is Status.ABSENT else path


def _fits(
    entry: BlacklistEntry, machine_ids: MachineIds | None, text: str | None
) -> bool:
    if machine_ids is not None and entry.machine.machine_id not in machine_ids:
        return False
    if text is None:
        return True
    said = "" if entry.report is None else entry.report.provider_message
    wanted = text.casefold()
    return wanted in entry.reason.casefold() or wanted in said.casefold()


def read_blacklist(
    root: Path, *, machine_ids: MachineIds | None = None, text: str | None = None
) -> BlacklistListing:
    """List the blacklist under state root ``root``, by provider and machine number.

    ``machine_ids`` keeps the entries with one of these numbers. ``text`` is plain
    text, looked for without regard to case in the reason and the provider
    message. A damaged entry raises ``StateError``, also one the filters would
    leave out.
    """
    path = published_root(root)
    if path is None:
        return BlacklistListing(has_records=False)
    with installation(path) as tree, snapshot(tree) as db:
        try:
            entries = blacklist(db)
        except sqlite3.Error as error:
            message = "Cannot read state snapshot; check WAL access and integrity"
            raise StateError(message) from error
    kept = tuple(entry for entry in entries if _fits(entry, machine_ids, text))
    return BlacklistListing(kept, len(entries) - len(kept))
