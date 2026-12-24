#!/usr/bin/env python3
# Drive trusted one-step migrations against real state with archived history.
"""The target is the synthetic next shape from the source-backup tests."""

from typing import TYPE_CHECKING

from deletion_support import empty_ledger
from history_support import refused, transfer
from migration_source_support import EXTRA_DDL, evidence_v2

from compute_ops.core.state.backup_snapshot_evidence import SnapshotEvidence, capture
from compute_ops.core.state.connections import connection
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.migration_atomic import MigrationStep, migrate_atomic
from compute_ops.core.state.schema import SCHEMA_VERSION
from compute_ops.core.state.transactions import atomic

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Callable
    from pathlib import Path

    from deletion_support import Ledger

type Transform = Callable[[sqlite3.Connection], None]
type Reader = Callable[[sqlite3.Connection], SnapshotEvidence]


def seeded(directory: Path) -> Ledger:
    """Build a bound installation holding one archived terminal attempt."""
    ledger = empty_ledger(directory)
    transfer(ledger, refused(ledger).op_id)
    return ledger


def adding_extra(db: sqlite3.Connection) -> None:
    """Apply the synthetic change: one real table with one row."""
    db.execute(EXTRA_DDL)
    db.execute("INSERT INTO extra (note) VALUES ('one')")


def step_for(transform: Transform, *, source: int = SCHEMA_VERSION) -> MigrationStep:
    """Pair the current reader with the synthetic one."""
    return MigrationStep(source, source + 1, capture, transform, evidence_v2)


def previewed(ledger: Ledger) -> SnapshotEvidence:
    """Read the confirmed source evidence in its own fresh snapshot."""
    with snapshot(ledger.path) as db:
        return capture(db)


def migrate(
    ledger: Ledger,
    transform: Transform = adding_extra,
    confirmed: SnapshotEvidence | None = None,
    step: MigrationStep | None = None,
) -> SnapshotEvidence:
    """Open the writer connection and run one step against a preview."""
    evidence = confirmed or previewed(ledger)
    with connection(ledger.path, ledger.owner) as db:
        return migrate_atomic(db, step or step_for(transform), evidence)


def committed(ledger: Ledger, reader: Reader) -> SnapshotEvidence:
    """Read what is committed through a separate reader for a given schema."""
    with connection(ledger.path) as db, atomic(db, write=False):
        return reader(db)
