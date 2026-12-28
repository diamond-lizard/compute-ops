#!/usr/bin/env python3
# Imported by the blacklist tests: build entries and write them to real state.
"""Writes go through the writer lock and one stamped transaction."""

from contextlib import contextmanager
from typing import TYPE_CHECKING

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
    import sqlite3
    from collections.abc import Iterator

    from state_fixtures import Bound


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
