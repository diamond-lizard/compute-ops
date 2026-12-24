#!/usr/bin/env python3
# Check that every failed step rolls back, preserving history and the version.
"""Deferred, invariant, control and tampering failures all leave the source intact."""

from typing import TYPE_CHECKING

import pytest
from migration_atomic_support import adding_extra, committed, migrate, previewed, seeded

from compute_ops.core.state.backup_snapshot_evidence import capture
from compute_ops.core.state.schema import SCHEMA_VERSION, StateError

if TYPE_CHECKING:
    import sqlite3
    from pathlib import Path

    from migration_atomic_support import Transform


def _orphan(db: sqlite3.Connection) -> None:
    db.execute(
        "CREATE TABLE extra (id INTEGER PRIMARY KEY, note TEXT NOT NULL, "
        "owner TEXT REFERENCES installation (installation_id) "
        "DEFERRABLE INITIALLY DEFERRED)"
    )
    db.execute("INSERT INTO extra (note, owner) VALUES ('one', 'missing')")


def _wrong_table(db: sqlite3.Connection) -> None:
    db.execute("CREATE TABLE other (id INTEGER PRIMARY KEY)")


def _half_done(db: sqlite3.Connection) -> None:
    adding_extra(db)
    db.execute("INSERT INTO extra (id, note) VALUES (1, 'duplicate')")


def _rebinds(db: sqlite3.Connection) -> None:
    adding_extra(db)
    trigger = db.execute(
        "SELECT sql FROM sqlite_schema WHERE name = 'immutable_binding'"
    ).fetchone()[0]
    db.execute("DROP TRIGGER immutable_binding")
    db.execute("UPDATE binding SET account_id = '0001:other'")
    db.execute(trigger)


def _bumps_itself(db: sqlite3.Connection) -> None:
    adding_extra(db)
    db.execute("UPDATE installation SET revision = revision + 1")


def _commits(db: sqlite3.Connection) -> None:
    adding_extra(db)
    db.execute("COMMIT")


def _savepoint(db: sqlite3.Connection) -> None:
    db.execute("SAVEPOINT inner_step")
    adding_extra(db)
    db.execute("RELEASE inner_step")


@pytest.mark.parametrize(
    ("transform", "message"),
    [
        (_orphan, "Broken state references"),
        (_wrong_table, "admitted synthetic state"),
        (_half_done, "Migration step failed"),
        (_rebinds, "identity, bindings or revision"),
        (_bumps_itself, "changed during the transaction"),
        (_commits, "Migration step failed"),
        (_savepoint, "Migration step failed"),
    ],
)
def test_failed_step_leaves_the_source_and_history_unchanged(
    tmp_path: Path, transform: Transform, message: str
) -> None:
    ledger = seeded(tmp_path)
    before = previewed(ledger)
    with pytest.raises(StateError, match=message):
        migrate(ledger, transform)
    after = committed(ledger, capture)
    assert after == before
    assert after.schema_version == SCHEMA_VERSION


def test_failed_step_does_not_block_a_later_clean_run(tmp_path: Path) -> None:
    ledger = seeded(tmp_path)
    before = previewed(ledger)
    with pytest.raises(StateError, match="Migration step failed"):
        migrate(ledger, _commits)
    target = migrate(ledger, confirmed=before)
    assert target.schema_version == SCHEMA_VERSION + 1
    assert target.stamp.revision == before.stamp.revision + 1
