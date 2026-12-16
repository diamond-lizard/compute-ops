#!/usr/bin/env python3
# Project logical switch evidence from real, independently verified snapshots.
"""Derive recovery expectations from the source, never the installation under test."""

import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass

from vast_engine.state.database import verify_integrity
from vast_engine.state.publication_queries import SELECTS
from vast_engine.state.publication_seal import Evidence, Pins, Row, inventory
from vast_engine.state.recovery import RestoreReceipt
from vast_engine.state.schema import StateError
from vast_engine.state.transactions import Stamp, inspect_state


def observed(db: sqlite3.Connection, pins: Pins) -> Evidence:
    """Read the actual catalog, binding and rows inside one scoped transaction."""
    current = inspect_state(db)
    verify_integrity(db)
    tables = tuple(inventory(db.execute(sql)) for _, sql in SELECTS)
    return Evidence(current, tables, pins)


@dataclass(frozen=True, slots=True)
class Transformation:
    """Independently expected recovery identity and retirement evidence."""

    incoming: Stamp
    receipt: RestoreReceipt

    def _rows(self, db: sqlite3.Connection, name: str, sql: str) -> Iterator[Row]:
        """Project all changes to one table, retaining unrelated historical rows."""
        key = self.incoming.installation_id
        at = self.receipt.installed_at
        if name == "pin_write":
            return
        cursor = db.execute(sql)
        cursor.row_factory = sqlite3.Row
        for row in cursor:
            yield self._transform(db, name, row)
        if name == "restoration":
            gap = self.receipt.inspection_gap
            ack = self.receipt.progress_loss_ack_at
            yield key, self.receipt.snapshot_id, at, gap, ack, None, None
        elif name == "account_change":
            yield from (
                (
                    key,
                    c.incoming.provider,
                    c.old_account,
                    c.incoming.account_id,
                    c.acknowledged_at,
                )
                for c in self.receipt.changes
            )
        elif name == "retired_pin_write":
            yield from ((key, *p) for p in db.execute("SELECT * FROM pin_write"))

    def _transform(self, db: sqlite3.Connection, name: str, row: sqlite3.Row) -> Row:
        at = self.receipt.installed_at
        if name == "installation":
            return 1, self.incoming.installation_id, 1, row["primary_provider"]
        if name == "operation" and row["disposition"] in ("open", "unresolved"):
            return _replace(row, disposition="retired", changed_at=at, ended_at=at)
        if name == "deletion" and row["retired_at"] is None:
            return _replace(row, retired_at=at)
        if name == "rental":
            return _rental(db, row)
        return tuple(row)

    def expected(self, db: sqlite3.Connection, pins: Pins) -> Evidence:
        """Require a distinct installation and a complete independent source."""
        source = inspect_state(db)
        verify_integrity(db)
        if source.installation_id == self.incoming.installation_id:
            message = "Cannot reuse the source installation identity"
            raise StateError(message)
        tables = tuple(inventory(self._rows(db, name, sql)) for name, sql in SELECTS)
        return Evidence(self.incoming, tables, pins)


def _replace(row: sqlite3.Row, **changes: str | int | None) -> Row:
    columns = row.keys()
    return tuple(changes.get(name, row[name]) for name in columns)


def _rental(db: sqlite3.Connection, row: sqlite3.Row) -> Row:
    if row["cleanup_policy"] not in ("eligible", "required"):
        q = "SELECT 1 FROM attempt WHERE op_id=? AND status IN('unclear','unconfirmed')"
        if db.execute(q, (row["op_id"],)).fetchone() is None:
            return tuple(row)
    volume = "retired" if row["attachment"] == "fresh" else row["volume_cleanup"]
    return _replace(
        row, retry_attempt_id=None, cleanup_policy="retired", volume_cleanup=volume
    )
