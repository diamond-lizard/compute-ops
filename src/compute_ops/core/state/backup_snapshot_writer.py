#!/usr/bin/env python3
# Grant the staged snapshot file write authority from the caller's writer lock.
"""Borrow the caller's writer lock and slot; never own or release either."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.connections import connection
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import atomic

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.state.backup_snapshot_evidence import (
        SchemaEvidence,
        SnapshotEvidence,
    )
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.write_slot import WriteSlot

type Copier = Callable[[sqlite3.Connection, sqlite3.Connection], None]


@dataclass(frozen=True, slots=True, eq=False)
class SnapshotWriter:
    """Structurally a connection writer for exactly one staged database path."""

    lock: WriterLock
    path: Path

    def require_writer(self, path: Path) -> WriteSlot:
        """Verify live ownership and the exact path, then lend the write slot."""
        if path != self.path:
            message = "Writer grant covers only the staged backup snapshot"
            raise StateError(message)
        self.lock.require_root(self.lock.root)
        return self.lock.write_slot


def write_copy(
    source: sqlite3.Connection, writer: SnapshotWriter, path: Path, copy: Copier
) -> None:
    """Create the file exclusively, copy, then checkpoint fully before close."""
    with connection(path, writer, create=True) as db:
        copy(source, db)
        if db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone() != (0, 0, 0):
            message = "Backup snapshot checkpoint incomplete; file kept unverified"
            raise StateError(message)


def read_copy(
    writer: SnapshotWriter, path: Path, read: SchemaEvidence
) -> SnapshotEvidence:
    """Read the copy through a new connection; SQLite removes its companions."""
    with connection(path, writer) as db, atomic(db, write=False):
        return read(db)
