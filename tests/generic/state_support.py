#!/usr/bin/env python3
# Supply isolated database paths and account evidence in state tests.
"""Confine each simulated writer to its own disposable directory."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from vast_engine.state.bindings import VerifiedAccount
from vast_engine.state.database import initialize, snapshot
from vast_engine.state.operation_ids import Coverage, OperationIds, allocate_id
from vast_engine.state.transactions import Stamp, stamp
from vast_engine.state.write_slot import WriteSlot

if TYPE_CHECKING:
    import sqlite3
    from pathlib import Path

ACCOUNT: Final = VerifiedAccount("vast", "0001:owner", 1_700_000_000_000_000)
SECOND: Final = VerifiedAccount("another", "0001:owner", ACCOUNT.verified_at)


@dataclass(frozen=True, slots=True)
class PrivateWriter:
    """Test-only ownership evidence, not an operating-system lock."""

    directory: Path
    _slot: WriteSlot = field(default_factory=WriteSlot, init=False, compare=False)

    def require_writer(self, path: Path) -> WriteSlot:
        """Reject a database outside the isolated test directory."""
        if path.parent != self.directory:
            message = "Wrong writer directory"
            raise PermissionError(message)
        return self._slot


def staged(directory: Path) -> tuple[Path, PrivateWriter, Stamp]:
    """Create an isolated database at a URI-sensitive filename."""
    path = directory / "state #1?mode=ro.sqlite"
    owner = PrivateWriter(directory)
    return path, owner, initialize(path, owner, ACCOUNT)


def observed(path: Path) -> Stamp:
    """Return a fresh installation and revision from a separate connection."""
    with snapshot(path) as db:
        return stamp(db)


def new_id(db: sqlite3.Connection) -> OperationIds:
    """Supply one isolated operation identity to SQL-only fixtures."""
    return OperationIds(db, allocate_id(db))


def owned(db: sqlite3.Connection) -> Coverage:
    """Supply test-only coverage for the disposable ledger's existing owners."""
    rows = db.execute("SELECT op_id FROM operation")
    return Coverage(db, frozenset(row[0] for row in rows))
