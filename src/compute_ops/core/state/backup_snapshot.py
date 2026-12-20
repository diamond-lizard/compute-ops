#!/usr/bin/env python3
# Copy a borrowed live snapshot into a new private SQLite file and verify it.
"""The caller owns the stage and publication; this module never deletes anything."""

import sqlite3
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state import backup_snapshot_files as files
from compute_ops.core.state.backup_snapshot_evidence import (
    Admission,
    SchemaEvidence,
    SnapshotEvidence,
    capture,
    require_same,
)
from compute_ops.core.state.backup_snapshot_writer import (
    Copier,
    SnapshotWriter,
    read_copy,
    write_copy,
)
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.locks import WriterLock


@dataclass(frozen=True, slots=True)
class BackupSnapshot:
    """Verified file facts plus the evidence captured from the source."""

    name: str
    evidence: SnapshotEvidence
    size: int
    digest: str


@dataclass(frozen=True, slots=True)
class _Plan:
    copy: Copier
    read: SchemaEvidence
    admission: Admission | None


def _verified(
    source: sqlite3.Connection,
    writer: SnapshotWriter,
    path: Path,
    plan: _Plan,
    parent: int,
) -> BackupSnapshot:
    admitted = plan.admission
    expected = plan.read(source) if admitted is None else admitted.observed
    files.require_fresh(parent)
    write_copy(source, writer, path, plan.copy)
    files.require_closed(parent)
    inode = files.identity(parent)
    actual = read_copy(writer, path, plan.read)
    files.require_closed(parent)
    require_same(expected, actual)
    size, digest = files.digest(parent, inode)
    return BackupSnapshot(files.NAME, expected, size, digest)


def copy_snapshot(
    source: sqlite3.Connection,
    owner: WriterLock,
    path: Path,
    copy: Copier = sqlite3.Connection.backup,
    admission: Admission | None = None,
) -> BackupSnapshot:
    """Copy to ``path`` (snapshot.sqlite3) in a private stage directory.

    ``source`` is a borrowed open snapshot; ``owner`` the caller's live writer
    lock. The copy keeps WAL commits, is checkpointed, closed, reopened and
    compared with evidence from ``source``. On failure the file stays, unverified,
    for the caller to discard with its stage; never publish it. Without
    ``admission`` only the current schema is accepted; migration code passes the
    evidence reader of one admitted schema plus its source evidence instead.
    """
    if not source.in_transaction:
        message = "Expected an open source snapshot for the backup copy"
        raise StateError(message)
    writer = SnapshotWriter(owner, path)
    plan = _Plan(copy, capture if admission is None else admission.read, admission)
    try:
        with files.pinned_parent(path) as parent:
            return _verified(source, writer, path, plan, parent)
    except sqlite3.Error as error:
        message = "Cannot copy or verify the backup snapshot; check space and locks"
        raise StateError(message) from error
