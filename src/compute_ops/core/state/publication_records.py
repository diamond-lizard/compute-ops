#!/usr/bin/env python3
# Project logical switch evidence from real, independently verified snapshots.
"""Derive recovery expectations from the source, never the installation under test."""

import sqlite3
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.database import verify_integrity
from compute_ops.core.state.publication_queries import SELECTS
from compute_ops.core.state.publication_rows import replace_row, retire_rental
from compute_ops.core.state.publication_seal import Evidence, Pins, Row, inventory
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import Stamp, inspect_state

if TYPE_CHECKING:
    from collections.abc import Iterator

    from compute_ops.core.state.recovery import RestoreReceipt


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
            return replace_row(row, disposition="retired", changed_at=at, ended_at=at)
        if name == "deletion" and row["retired_at"] is None:
            return replace_row(row, retired_at=at)
        if name == "rental":
            return retire_rental(db, row)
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
