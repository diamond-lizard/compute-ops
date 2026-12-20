#!/usr/bin/env python3
# Open a read-only source snapshot whose schema the caller has admitted.
"""Bypass only the current-schema gate; the guarded connection stays unchanged."""

import sqlite3
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.connections import connection
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import atomic

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from compute_ops.core.state.backup_snapshot_evidence import (
        SchemaEvidence,
        SnapshotEvidence,
    )
    from compute_ops.core.state.installation import Installation


@dataclass(frozen=True, slots=True)
class MigrationSnapshot:
    """The open read transaction and the evidence read inside it."""

    db: sqlite3.Connection
    evidence: SnapshotEvidence


@contextmanager
def migration_snapshot(
    source: Path | Installation, read: SchemaEvidence
) -> Iterator[MigrationSnapshot]:
    """Yield a read transaction after ``read`` admitted and described its schema.

    Uses the ordinary read-only connection, so WAL, identity and installation
    checks apply. ``read`` replaces the current-schema inspection: it must admit
    the exact catalog, application id and version and validate integrity and
    bindings. A refusal is its own error; SQLite failures become ``StateError``.
    """
    with ExitStack() as stack:
        try:
            db = stack.enter_context(connection(source))
            stack.enter_context(atomic(db, write=False))
            evidence = read(db)
        except sqlite3.Error as error:
            message = "Cannot read migration source; check WAL access and integrity"
            raise StateError(message) from error
        yield MigrationSnapshot(db, evidence)
