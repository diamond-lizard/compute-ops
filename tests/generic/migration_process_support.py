#!/usr/bin/env python3
# Run a real migration in a spawned child that pauses inside its transaction.
"""The pause sits in the step, after the backup is published and before commit."""

from typing import TYPE_CHECKING

from migration_atomic_support import adding_extra
from migration_source_support import fingerprint
from migration_workflow_support import recipe

from compute_ops.core.state.backup_media import BackupMedia
from compute_ops.core.state.migration import _migrate

if TYPE_CHECKING:
    import sqlite3
    from multiprocessing.connection import Connection
    from pathlib import Path


def migrate_and_pause(root: Path, phase: str, _: None, pipe: Connection) -> None:
    """Run in a spawned interpreter only; the parent terminates it with SIGKILL."""

    def apply(db: sqlite3.Connection) -> None:
        adding_extra(db)
        pipe.send_bytes(phase.encode())
        pipe.poll(30)
        raise AssertionError

    _migrate(root, lambda _: True, fingerprint, BackupMedia(), recipe(apply))
