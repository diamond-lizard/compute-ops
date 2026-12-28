#!/usr/bin/env python3
# Import through compute_ops.maintenance to add or remove a blacklisted machine.
"""One stamped transaction under the writer lock; no account or provider is used."""

from contextlib import contextmanager
from typing import TYPE_CHECKING, Final

from compute_ops.core.blacklist_listing import published_root
from compute_ops.core.state.blacklist_types import BlacklistEntry
from compute_ops.core.state.blacklist_writes import (
    add_to_blacklist,
    remove_from_blacklist,
)
from compute_ops.core.state.connections import connection
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.recovery import require_normal
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.core.state.transactions import transaction

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Callable, Iterator
    from pathlib import Path

    from compute_ops.core.state.blacklist_types import Machine
    from compute_ops.core.state.blacklist_writes import Addition

NO_REASON: Final = "No reason was given"


class NoRecordsError(StateError):
    """The state directory holds no records yet, so nothing was changed."""


@contextmanager
def _changing(root: Path) -> Iterator[sqlite3.Connection]:
    """Write to existing records; a pending restoration recovery refuses."""
    path = published_root(root)
    if path is None:
        message = f"There are no records at {root} yet; nothing was changed"
        raise NoRecordsError(message)
    with writer(path) as owner:
        expected = local_evidence(owner.root).observed
        with (
            installation(owner.root, owner) as tree,
            connection(tree.path, tree) as db,
            transaction(db, expected),
        ):
            require_normal(db)
            yield db


def checked_reason(reason: str | None) -> str:
    """Return the reason to record; a blank one raises ``ValueError``."""
    if reason is None:
        return NO_REASON
    if not reason.strip():
        message = "A blacklist reason cannot be blank"
        raise ValueError(message)
    return reason


def blacklist_machine(
    root: Path,
    machine: Machine,
    clock: Callable[[], int],
    reason: str | None = None,
) -> Addition:
    """Put ``machine`` on the blacklist of state root ``root`` as the operator.

    ``clock`` returns UTC microseconds since the epoch. Without ``reason`` the
    entry says that none was given; a blank one raises ``ValueError``. A machine
    already listed keeps its entry, and the result says so. The returned entry
    holds the reason as stored: one printable line, possibly shortened. A
    database failure during the write raises ``sqlite3.Error``; it is rolled back.
    """
    said = checked_reason(reason)
    with _changing(root) as db:
        entry = BlacklistEntry(machine=machine, added_at=clock(), reason=said)
        return add_to_blacklist(db, entry)


def unblacklist_machine(root: Path, machine: Machine) -> bool:
    """Remove the entry, whoever added it; False says that it was not listed.

    A database failure during the write raises ``sqlite3.Error``; it is rolled
    back.
    """
    with _changing(root) as db:
        return remove_from_blacklist(db, machine)
