#!/usr/bin/env python3
# Capture the logical identity of one SQLite snapshot as comparable evidence.
"""Derive every expectation from the borrowed source, never from its copy."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.publication_queries import SELECTS
from compute_ops.core.state.publication_records import observed
from compute_ops.core.state.publication_seal import inventory
from compute_ops.core.state.report_evidence import accounts
from compute_ops.core.state.schema import APPLICATION_ID, SCHEMA_VERSION, StateError

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Callable

    from compute_ops.core.state.report_evidence import Bindings
    from compute_ops.core.state.transactions import Stamp

type Tables = tuple[tuple[str, bytes], ...]
type SchemaEvidence = Callable[[sqlite3.Connection], SnapshotEvidence]


class SnapshotMismatchError(StateError):
    """A copy differs from its source at capture; never present it as valid."""


@dataclass(frozen=True, slots=True)
class SnapshotEvidence:
    """Header, identity, bindings and canonical row digests of every table."""

    application_id: int
    schema_version: int
    stamp: Stamp
    bindings: Bindings
    tables: Tables

    @property
    def bindings_digest(self) -> str:
        """Hex digest of the ordered (provider, account) pairs."""
        return inventory(self.bindings).hex()

    @property
    def table_digests(self) -> tuple[tuple[str, str], ...]:
        """Table names in schema order with hex digests of their row inventories."""
        return tuple((name, digest.hex()) for name, digest in self.tables)


@dataclass(frozen=True, slots=True)
class Admission:
    """A caller-admitted schema: its evidence reader and the source evidence.

    ``read`` runs on the source and on the reopened copy; ``observed`` is what it
    returned for the source snapshot being copied.
    """

    read: SchemaEvidence
    observed: SnapshotEvidence


def capture(db: sqlite3.Connection) -> SnapshotEvidence:
    """Read header, catalog, integrity and all rows inside the open transaction."""
    logical = observed(db, ())
    header = (
        db.execute("PRAGMA application_id").fetchone()[0],
        db.execute("PRAGMA user_version").fetchone()[0],
    )
    if header != (APPLICATION_ID, SCHEMA_VERSION):
        message = "Backup supports only the current state schema; migrate first"
        raise StateError(message)
    names = (name for name, _ in SELECTS)
    tables = tuple(zip(names, logical.tables, strict=True))
    return SnapshotEvidence(*header, logical.stamp, accounts(db), tables)


def require_same(expected: SnapshotEvidence, actual: SnapshotEvidence) -> None:
    """Reject a stale, foreign or altered copy even if it is internally valid."""
    if actual.stamp != expected.stamp:
        message = "Backup snapshot is stale or from another installation"
        raise SnapshotMismatchError(message)
    if actual != expected:
        message = "Backup snapshot differs from its source at capture"
        raise SnapshotMismatchError(message)
