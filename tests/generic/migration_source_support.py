#!/usr/bin/env python3
# Build a synthetic next version beside the real current catalog for tests.
"""Production stops at its current version; only this helper admits the extra table."""

import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING

from compute_ops.core.state.backup_snapshot_evidence import SnapshotEvidence
from compute_ops.core.state.database import verify_integrity
from compute_ops.core.state.publication_queries import SELECTS
from compute_ops.core.state.publication_seal import inventory
from compute_ops.core.state.report_evidence import accounts
from compute_ops.core.state.schema import (
    _EXPECTED,
    APPLICATION_ID,
    SCHEMA_VERSION,
    StateError,
)
from compute_ops.core.state.transactions import stamp

if TYPE_CHECKING:
    from pathlib import Path

VERSION = SCHEMA_VERSION + 1
EXTRA = "extra"
EXTRA_DDL = "CREATE TABLE extra (id INTEGER PRIMARY KEY, note TEXT NOT NULL)"
_CATALOG = "SELECT sql FROM sqlite_schema WHERE name NOT GLOB 'sqlite_*'"


def fingerprint(_: Path) -> tuple[str, ...]:
    """Stand in for the local key fingerprint tool."""
    return ("SHA256:local-test-key",)


def _live(root: Path) -> sqlite3.Connection:
    return sqlite3.connect(root / "active" / "state.sqlite3", autocommit=True)


def upgrade(root: Path, note: str = "one") -> None:
    """Turn the closed current state into the synthetic next shape."""
    with closing(_live(root)) as db:
        db.execute(EXTRA_DDL)
        db.execute("INSERT INTO extra (note) VALUES (?)", (note,))
        db.execute(f"PRAGMA user_version = {VERSION}")


def add_row(root: Path, note: str) -> None:
    """Change the closed synthetic state without touching the installation row."""
    with closing(_live(root)) as db:
        db.execute("INSERT INTO extra (note) VALUES (?)", (note,))


def evidence_v2(db: sqlite3.Connection) -> SnapshotEvidence:
    """Admit exactly the synthetic catalog and describe all its rows."""
    header = (
        db.execute("PRAGMA application_id").fetchone()[0],
        db.execute("PRAGMA user_version").fetchone()[0],
    )
    catalog = {row[0] for row in db.execute(_CATALOG)}
    if header != (APPLICATION_ID, VERSION) or catalog != _EXPECTED | {EXTRA_DDL}:
        message = "Not the admitted synthetic state"
        raise StateError(message)
    current = stamp(db)
    verify_integrity(db)
    tables = tuple((name, inventory(db.execute(sql))) for name, sql in SELECTS)
    extra = (EXTRA, inventory(db.execute("SELECT * FROM extra")))
    return SnapshotEvidence(*header, current, accounts(db), (*tables, extra))
