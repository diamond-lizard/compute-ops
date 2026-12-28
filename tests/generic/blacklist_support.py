#!/usr/bin/env python3
# Imported by the blacklist tests: build entries and write them to real state.
"""Writes go through the writer lock and one stamped transaction, except tampering."""

import sqlite3
from contextlib import closing, contextmanager
from typing import TYPE_CHECKING, Final

from restore_preflight_support import active_database
from state_fixtures import committed, viewed

from compute_ops.core.state.blacklist_types import (
    BlacklistEntry,
    Machine,
    ProgramReport,
)
from compute_ops.core.state.blacklist_writes import add_to_blacklist
from compute_ops.core.state.locks import writer
from compute_ops.core.state.transactions import stamp

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from state_fixtures import Bound

# Lists machine 20 as ``by_operator(20)`` does, but leaves the revision alone.
UNSTAMPED: Final = (
    "INSERT INTO blacklist (provider, machine_id, added_at, added_by, reason) "
    "VALUES ('vast', 20, 5, 'operator', 'slow disk')"
)
# The refusal of a rental of machine 20, listed by ``by_operator(20)``.
REFUSAL: Final = (
    "renting is refused: vast machine 20 is blacklisted since "
    "1970-01-01T00:00:00+00:00: slow disk. No instance was created. To remove "
    "the entry, run `compute-ops blacklist remove --provider vast 20` with the "
    "same --config-file, if you used one."
)


def tampered(root: Path, statement: str) -> None:
    """Change the database past its constraints and without the writer's steps."""
    with closing(sqlite3.connect(active_database(root), autocommit=True)) as raw:
        raw.execute("PRAGMA ignore_check_constraints = ON")
        raw.execute(statement)


def by_operator(machine_id: int = 7, provider: str = "vast") -> BlacklistEntry:
    """Return an entry as the operator would add it."""
    return BlacklistEntry(
        machine=Machine(provider, machine_id), added_at=5, reason="slow disk"
    )


def by_program(machine_id: int = 8, said: str = "boot failed") -> BlacklistEntry:
    """Return an automatic entry for instance 41."""
    return BlacklistEntry(
        machine=Machine("vast", machine_id),
        added_at=6,
        reason="startup failed",
        report=ProgramReport("41", said),
    )


@contextmanager
def writing(bound: Bound) -> Iterator[sqlite3.Connection]:
    """Run one stamped transaction under the real writer lock."""
    with writer(bound.root) as owner, committed(owner, bound.account) as db:
        yield db


def revision(bound: Bound) -> int:
    """Read the installation's current revision."""
    with viewed(bound.root) as db:
        return stamp(db).revision


def added(bound: Bound, *entries: BlacklistEntry) -> None:
    """Put each new entry on the list in its own transaction."""
    for entry in entries:
        with writing(bound) as db:
            assert add_to_blacklist(db, (entry,)).added
