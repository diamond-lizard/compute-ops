#!/usr/bin/env python3
# Open the verified private backup copy as a read snapshot for staging.
"""The copy is re-proved against the manifest, never trusted from earlier."""

import sqlite3
from contextlib import ExitStack, contextmanager
from typing import TYPE_CHECKING

from compute_ops.core.state.backup_snapshot_evidence import capture
from compute_ops.core.state.backup_snapshot_files import NAME, identity
from compute_ops.core.state.connections import connection
from compute_ops.core.state.managed_paths import verify_directory
from compute_ops.core.state.restore_verify_database import require_same
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import atomic

if TYPE_CHECKING:
    from collections.abc import Iterator

    from compute_ops.core.state.restore_verify import OpenBackup


def _read(stack: ExitStack, opened: OpenBackup) -> sqlite3.Connection:
    """Open the copy and capture its evidence inside one read transaction."""
    try:
        db = stack.enter_context(connection(opened.space.path / NAME))
        stack.enter_context(atomic(db, write=False))
        require_same(opened.manifest, capture(db))
    except sqlite3.Error as error:
        message = "Cannot read the private copy of the backup database"
        raise StateError(message) from error
    return db


@contextmanager
def source_snapshot(opened: OpenBackup) -> Iterator[sqlite3.Connection]:
    """Yield a read snapshot whose evidence equals the manifest's expectations."""
    space = opened.space
    verify_directory(space.path, space.fd)
    copy = identity(space.fd)
    with ExitStack() as stack:
        db = _read(stack, opened)
        verify_directory(space.path, space.fd)
        if identity(space.fd) != copy:
            message = "Private database copy was replaced during staging"
            raise StateError(message)
        yield db
