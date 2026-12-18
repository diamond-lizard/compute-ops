#!/usr/bin/env python3
# Build a synthetic version 2 state beside the real version 1 catalog for tests.
"""Production stays at version 1; only this helper admits the extra table."""

import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING

from vast_engine.state.backup_snapshot_evidence import SnapshotEvidence
from vast_engine.state.database import verify_integrity
from vast_engine.state.publication_queries import SELECTS
from vast_engine.state.publication_seal import inventory
from vast_engine.state.report_evidence import accounts
from vast_engine.state.schema import _EXPECTED, APPLICATION_ID, StateError
from vast_engine.state.transactions import stamp

if TYPE_CHECKING:
    from pathlib import Path

VERSION = 2
EXTRA = "extra"
EXTRA_DDL = "CREATE TABLE extra (id INTEGER PRIMARY KEY, note TEXT NOT NULL)"
_CATALOG = "SELECT sql FROM sqlite_schema WHERE name NOT GLOB 'sqlite_*'"


def fingerprint(_: Path) -> tuple[str, ...]:
    """Stand in for the local key fingerprint tool."""
    return ("SHA256:local-test-key",)


def _live(root: Path) -> sqlite3.Connection:
    return sqlite3.connect(root / "active" / "state.sqlite3", autocommit=True)


def upgrade(root: Path, note: str = "one") -> None:
    """Turn the closed version 1 state into the synthetic version 2 shape."""
    with closing(_live(root)) as db:
        db.execute(EXTRA_DDL)
        db.execute("INSERT INTO extra (note) VALUES (?)", (note,))
        db.execute(f"PRAGMA user_version = {VERSION}")


def add_row(root: Path, note: str) -> None:
    """Change the closed version 2 state without touching the installation row."""
    with closing(_live(root)) as db:
        db.execute("INSERT INTO extra (note) VALUES (?)", (note,))


def evidence_v2(db: sqlite3.Connection) -> SnapshotEvidence:
    """Admit exactly the synthetic version 2 catalog and describe all its rows."""
    header = (
        db.execute("PRAGMA application_id").fetchone()[0],
        db.execute("PRAGMA user_version").fetchone()[0],
    )
    catalog = {row[0] for row in db.execute(_CATALOG)}
    if header != (APPLICATION_ID, VERSION) or catalog != _EXPECTED | {EXTRA_DDL}:
        message = "Not the admitted synthetic version 2 state"
        raise StateError(message)
    current = stamp(db)
    verify_integrity(db)
    tables = tuple((name, inventory(db.execute(sql))) for name, sql in SELECTS)
    extra = (EXTRA, inventory(db.execute("SELECT * FROM extra")))
    return SnapshotEvidence(*header, current, accounts(db), (*tables, extra))
