#!/usr/bin/env python3
# Copy a borrowed live snapshot into a new private SQLite file and verify it.
"""The caller owns the stage and publication; this module never deletes anything."""

import sqlite3
from dataclasses import dataclass
from typing import TYPE_CHECKING

from vast_engine.state import backup_snapshot_files as files
from vast_engine.state.backup_snapshot_evidence import (
    SnapshotEvidence,
    capture,
    require_same,
)
from vast_engine.state.backup_snapshot_writer import SnapshotWriter
from vast_engine.state.connections import connection
from vast_engine.state.schema import StateError
from vast_engine.state.transactions import atomic

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from vast_engine.state.locks import WriterLock

type Copier = Callable[[sqlite3.Connection, sqlite3.Connection], None]


@dataclass(frozen=True, slots=True)
class BackupSnapshot:
    """Verified file facts plus the evidence captured from the source."""

    name: str
    evidence: SnapshotEvidence
    size: int
    digest: str


def _write(
    source: sqlite3.Connection, writer: SnapshotWriter, path: Path, copy: Copier
) -> None:
    """Create the file exclusively, copy, then checkpoint fully before close."""
    with connection(path, writer, create=True) as db:
        copy(source, db)
        if db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone() != (0, 0, 0):
            message = "Backup snapshot checkpoint incomplete; file kept unverified"
            raise StateError(message)


def _reopen(writer: SnapshotWriter, path: Path) -> SnapshotEvidence:
    """Read the copy through a new connection; SQLite removes its companions."""
    with connection(path, writer) as db, atomic(db, write=False):
        return capture(db)


def _verified(
    source: sqlite3.Connection,
    writer: SnapshotWriter,
    path: Path,
    copy: Copier,
    parent: int,
) -> BackupSnapshot:
    expected = capture(source)
    files.require_fresh(parent)
    _write(source, writer, path, copy)
    files.require_closed(parent)
    inode = files.identity(parent)
    actual = _reopen(writer, path)
    files.require_closed(parent)
    require_same(expected, actual)
    size, digest = files.digest(parent, inode)
    return BackupSnapshot(files.NAME, expected, size, digest)


def copy_snapshot(
    source: sqlite3.Connection,
    owner: WriterLock,
    path: Path,
    copy: Copier = sqlite3.Connection.backup,
) -> BackupSnapshot:
    """Copy to ``path`` (snapshot.sqlite3) in a private stage directory.

    ``source`` is a borrowed open snapshot; ``owner`` the caller's live writer
    lock. The copy keeps WAL commits, is checkpointed, closed, reopened and
    compared with evidence from ``source``. On failure the file stays, unverified,
    for the caller to discard with its stage; never publish it.
    """
    if not source.in_transaction:
        message = "Expected an open source snapshot for the backup copy"
        raise StateError(message)
    writer = SnapshotWriter(owner, path)
    try:
        with files.pinned_parent(path) as parent:
            return _verified(source, writer, path, copy, parent)
    except sqlite3.Error as error:
        message = "Cannot copy or verify the backup snapshot; check space and locks"
        raise StateError(message) from error
