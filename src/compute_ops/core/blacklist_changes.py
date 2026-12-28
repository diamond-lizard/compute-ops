#!/usr/bin/env python3
# Import through compute_ops.maintenance to add or remove blacklisted machines.
"""One stamped transaction under the writer lock; no account or provider is used."""

from contextlib import contextmanager
from typing import TYPE_CHECKING

from compute_ops.core.blacklist_additions import checked_addition, operator_entries
from compute_ops.core.blacklist_listing import published_root
from compute_ops.core.state.blacklist_types import require_provider_name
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

    from compute_ops.core.state.blacklist_writes import Addition
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.machine_ids import MachineIds


class NoRecordsError(StateError):
    """The state directory holds no records yet, so nothing was changed."""


@contextmanager
def changing_held(owner: WriterLock) -> Iterator[sqlite3.Connection]:
    """Write under a held writer; a pending restoration recovery refuses."""
    expected = local_evidence(owner.root).observed
    with (
        installation(owner.root, owner) as tree,
        connection(tree.path, tree) as db,
        transaction(db, expected),
    ):
        require_normal(db)
        yield db


@contextmanager
def _changing(root: Path) -> Iterator[sqlite3.Connection]:
    """Write to existing records; a pending restoration recovery refuses."""
    path = published_root(root)
    if path is None:
        message = f"There are no records at {root} yet; nothing was changed"
        raise NoRecordsError(message)
    with writer(path) as owner, changing_held(owner) as db:
        yield db


def blacklist_machines(
    root: Path,
    provider: str,
    machine_ids: MachineIds,
    clock: Callable[[], int],
    reason: str | None = None,
) -> Addition:
    """Put these machines on the blacklist of state root ``root`` as the operator.

    All are added in one step, or none. ``clock`` returns UTC microseconds since
    the epoch, read once for all new entries. Without ``reason`` they say that
    none was given. A blank one or more than 1,000 machines raise ``ValueError``.
    A machine already listed keeps its entry, and the result says which. The
    returned entries hold the reason as stored: one printable line, possibly
    shortened. A database failure during the write raises ``sqlite3.Error``; it
    is rolled back.
    """
    said = checked_addition(provider, machine_ids, reason)
    with _changing(root) as db:
        entries = operator_entries(provider, machine_ids, clock(), said)
        return add_to_blacklist(db, entries)


def unblacklist_machines(root: Path, provider: str, machine_ids: MachineIds) -> int:
    """Remove these machines' entries, whoever added them; return how many.

    0 says that none was listed. Any number of machines may be named. A database
    failure during the write raises ``sqlite3.Error``; it is rolled back.
    """
    require_provider_name(provider)
    with _changing(root) as db:
        return remove_from_blacklist(db, provider, machine_ids)
