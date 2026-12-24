#!/usr/bin/env python3
# Extract restoration exposure from a guarded, read-only state snapshot.
"""One extraction serves the outgoing tree and the verified incoming copy."""

from typing import TYPE_CHECKING

from compute_ops.core.recovery.preflight_creates import read_creates
from compute_ops.core.recovery.preflight_deletes import read_deletes
from compute_ops.core.recovery.preflight_facets import (
    catalog_ok,
    read_bindings,
    read_recovery,
    read_stamp,
)
from compute_ops.core.recovery.preflight_gaps import Gaps, unseen
from compute_ops.core.recovery.preflight_resources import read_resources
from compute_ops.core.recovery.preflight_types import Exposure
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.sqlite_scope import StateConnection
from compute_ops.core.state.unseen_queries import CREATED, UNSHOWN

if TYPE_CHECKING:
    import sqlite3
    from pathlib import Path


def require_reader(db: sqlite3.Connection) -> StateConnection:
    """Accept only a scoped, query-only state handle inside a read transaction."""
    if (
        isinstance(db, StateConnection)
        and db.in_transaction
        and db.execute("PRAGMA query_only").fetchone() == (1,)
    ):
        return db
    message = "Expected a read-only state snapshot inside a transaction"
    raise StateError(message)


def capture_exposure(
    db: sqlite3.Connection, path: Path, instances: str = UNSHOWN
) -> Exposure:
    """Read what the snapshot shows and name, per part, what it could not.

    ``creates`` holds unresolved attempts and those of the ``instances`` query,
    by default the never seen ones, forgotten ones included. ``path`` is only the
    label gaps carry. An incompatible catalog or foreign identity reads nothing;
    otherwise a bad row never hides readable ones, and unreadable attempts stay
    typed blockers.
    """
    marker = require_reader(db).installation_id
    gaps = Gaps(path)
    if not catalog_ok(db, marker, gaps):
        return unseen(tuple(gaps.found))
    stamp = read_stamp(db, gaps)
    bindings = read_bindings(db, gaps)
    accounts = dict(bindings)
    creates, unread = read_creates(db, accounts, gaps, instances)
    deletes = read_deletes(db, accounts, gaps)
    resources, charges = read_resources(db, gaps)
    recovery = read_recovery(db, gaps)
    return Exposure(
        bindings=bindings,
        creates=creates,
        unreadable_creates=unread,
        volume_deletes=deletes,
        resources=resources,
        charges=charges,
        recovery=recovery,
        gaps=tuple(gaps.found),
        stamp=stamp,
    )


def capture_incoming(db: sqlite3.Connection, path: Path) -> Exposure:
    """Read a verified private copy and refuse anything not fully readable.

    Its ``creates`` also hold every instance not proven gone, seen or not: each
    preserves one the outgoing state has never seen.
    """
    if require_reader(db).installation_id is not None:
        message = "Incoming evidence must come from a private copy, not live state"
        raise StateError(message)
    exposure = capture_exposure(db, path, CREATED)
    if exposure.gaps or exposure.unreadable_creates:
        message = "Incoming snapshot cannot be fully read; choose a verified backup"
        raise StateError(message)
    return exposure
