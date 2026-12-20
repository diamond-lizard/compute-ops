#!/usr/bin/env python3
# Back up, then migrate under the caller's writer lock, reporting the backup.
"""Every failure after the backup is published names it and keeps its cause."""

import sqlite3
from typing import TYPE_CHECKING

from compute_ops.core.state.connections import connection
from compute_ops.core.state.installation import installation
from compute_ops.core.state.migration_atomic import migrate_atomic
from compute_ops.core.state.migration_source import backup_source_locked
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.backup_media import BackupMedia
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.migration_atomic import MigrationStep
    from compute_ops.core.state.migration_source import MigrationRequest
    from compute_ops.core.state.pin_files import Reader


def apply_migration(
    owner: WriterLock,
    step: MigrationStep,
    request: MigrationRequest,
    reader: Reader,
    media: BackupMedia,
) -> Path:
    """Publish the verified backup, migrate once and return the published path.

    SQLite failures become ``StateError`` here. The transaction has already
    rolled back, so the source keeps its version and revision, and the message
    points at the verified backup that was published first.
    """
    saved = backup_source_locked(owner, reader, media, request)
    try:
        with installation(owner.root, owner) as tree, connection(tree.path, tree) as db:
            migrate_atomic(db, step, request.expected)
    except (StateError, sqlite3.Error) as error:
        message = f"Migration failed; verified backup kept at {saved.path}: {error}"
        raise StateError(message) from error
    return saved.path
