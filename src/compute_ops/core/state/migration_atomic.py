#!/usr/bin/env python3
# Run one trusted schema step and its version bump in a single transaction.
"""Check the confirmed source, transform, check the result, then commit.

The step is package or test code, never user SQL. It receives the open
transaction and must not control it; the authorizer refuses transaction and
savepoint statements while it runs. Any refusal or failure rolls everything
back, so the database keeps its source version and revision.
"""

import sqlite3
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.database import verify_integrity
from compute_ops.core.state.migration_atomic_evidence import (
    read,
    require_source,
    require_target,
)
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import advance_revision, atomic

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.state.backup_snapshot_evidence import (
        SchemaEvidence,
        SnapshotEvidence,
    )

type Transform = Callable[[sqlite3.Connection], None]


@dataclass(frozen=True, slots=True)
class MigrationStep:
    """Trusted readers and transform for exactly one schema version increment.

    ``read_source`` and ``read_target`` run in the open transaction and must
    admit the exact catalog, application id and version, and validate
    integrity and bindings. ``transform`` changes schema and data only.
    """

    source_version: int
    target_version: int
    read_source: SchemaEvidence
    transform: Transform
    read_target: SchemaEvidence

    def __post_init__(self) -> None:
        """Reject a step that skips versions; steps compose one at a time."""
        if self.target_version != self.source_version + 1:
            message = "A migration step advances exactly one schema version"
            raise ValueError(message)


def _no_control(action: int, *_details: str | None) -> int:
    """Deny transaction and savepoint statements issued by a step."""
    if action in (sqlite3.SQLITE_TRANSACTION, sqlite3.SQLITE_SAVEPOINT):
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


def _transform(db: sqlite3.Connection, step: MigrationStep) -> None:
    db.set_authorizer(_no_control)
    try:
        step.transform(db)
    except sqlite3.Error as error:
        message = "Migration step failed; state is unchanged"
        raise StateError(message) from error
    finally:
        db.set_authorizer(None)


def migrate_atomic(
    db: sqlite3.Connection, step: MigrationStep, preview: SnapshotEvidence
) -> SnapshotEvidence:
    """Migrate one version under a writer connection; return the target evidence.

    The caller owns the writer lock, backup and confirmation. ``preview`` is the
    confirmed source evidence, including the installation and revision.
    """
    with atomic(db, write=True):
        require_source(db, step.read_source, preview, step.source_version)
        _transform(db, step)
        advance_revision(db, preview.stamp)
        db.execute(f"PRAGMA user_version = {int(step.target_version)}")
        verify_integrity(db)
        target = read(step.read_target, db)
        require_target(db, target, preview, step.target_version)
        return target
