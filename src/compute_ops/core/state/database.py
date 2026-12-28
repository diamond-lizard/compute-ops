#!/usr/bin/env python3
# Initialize private state and scope verified reads and account-dependent writes.
"""Local database operations. The caller owns filesystem and provider boundaries."""

import sqlite3
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, ExitStack, contextmanager
from typing import TYPE_CHECKING
from uuid import uuid4

from compute_ops.core.state.bindings import bind, require_proof
from compute_ops.core.state.blacklist_writes import insert_bounded
from compute_ops.core.state.connections import Writer, connection
from compute_ops.core.state.installation import Installation
from compute_ops.core.state.recovery import require_normal
from compute_ops.core.state.schema import StateError, create_schema, verify_schema
from compute_ops.core.state.transactions import (
    Stamp,
    atomic,
    inspect_state,
    stamp,
    transaction,
)

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.blacklist_types import BlacklistEntry
    from compute_ops.providers.base.verified_account import VerifiedAccount

type SnapshotReader = Callable[
    [Installation], AbstractContextManager[sqlite3.Connection]
]


def initialize(
    path: Path,
    owner: Writer,
    proof: VerifiedAccount | None,
    entries: tuple[BlacklistEntry, ...] = (),
) -> Stamp:
    """Create a staged installation listing the bounded ``entries``; publish nothing."""
    account = require_proof(proof)
    installation_id = uuid4().hex
    with connection(path, owner, create=True) as db, atomic(db, write=True):
        create_schema(db)
        bind(db, account)
        db.execute(
            "INSERT INTO installation "
            "(singleton, installation_id, revision, primary_provider) "
            "VALUES (1, ?, 1, ?)",
            (installation_id, account.provider),
        )
        for entry in entries:
            insert_bounded(db, entry)
        verify_schema(db)
        verify_integrity(db)
        return stamp(db)


def verify_integrity(db: sqlite3.Connection) -> None:
    """Check staged or maintenance state, not every routine read."""
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        message = "SQLite integrity check failed; restore a verified backup"
        raise StateError(message)
    if db.execute("PRAGMA foreign_key_check").fetchone() is not None:
        message = "Broken state references; restore a verified backup"
        raise StateError(message)


@contextmanager
def snapshot(source: Path | Installation) -> Iterator[sqlite3.Connection]:
    """Yield a short read-only local snapshot of an existing installation."""
    with ExitStack() as stack:
        try:
            db = stack.enter_context(connection(source))
            stack.enter_context(atomic(db, write=False))
            inspect_state(db)
        except sqlite3.Error as error:
            message = "Cannot read state snapshot; check WAL access and integrity"
            raise StateError(message) from error
        yield db


@contextmanager
def change(
    path: Path,
    owner: Writer,
    expected: Stamp,
    proof: VerifiedAccount | None,
) -> Iterator[sqlite3.Connection]:
    """Verify or establish the supplied account before any writes in this unit."""
    account = require_proof(proof)
    with connection(path, owner) as db, transaction(db, expected):
        require_normal(db)
        bind(db, account)
        yield db
