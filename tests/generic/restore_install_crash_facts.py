#!/usr/bin/env python3
# Read installed trees and root-level names independently of the library.
"""Plain read-only SQLite and file reads; nothing here uses restore code."""

import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING, Final, NamedTuple

from compute_ops.core.state.installation_files import DATABASE
from compute_ops.core.state.layout_entries import GUARD, MARKER, WRITER

if TYPE_CHECKING:
    from pathlib import Path

KEPT: Final = "unrelated.txt"
_GATE: Final = "SELECT snapshot_id, installed_at, inspection_gap FROM pending_recovery"
DELETES: Final = (
    "SELECT delete_id, op_id, kind, native_id, outcome, authorized_at, max_tries, "
    "resolved_at, retired_at FROM deletion ORDER BY delete_id"
)
TRIES: Final = (
    "SELECT delete_id, ordinal, outcome, reason_code, charged_at "
    "FROM delete_try ORDER BY delete_id, ordinal"
)
_IDENTITY: Final = "SELECT installation_id, revision FROM installation"


class Facts(NamedTuple):
    """What an independent reader sees in one tree, never the library's view."""

    identity: list[tuple[object, ...]]
    gate: list[tuple[object, ...]]
    deletes: list[tuple[object, ...]]
    tries: list[tuple[object, ...]]
    pins: dict[str, bytes]


class Kept(NamedTuple):
    """The root-level names, coordination inodes and unrelated sibling."""

    names: list[str]
    inodes: tuple[int, int]
    sibling: bytes


def rows(database: Path, sql: str, extra: str = "") -> list[tuple[object, ...]]:
    """Read through an independent read-only connection."""
    uri = database.as_uri() + "?mode=ro" + extra
    with closing(sqlite3.connect(uri, uri=True)) as db:
        return db.execute(sql).fetchall()


def outgoing(root: Path) -> tuple[bytes, dict[str, bytes]]:
    """Read the marker and pins of the active tree; its database may be missing."""
    active = root / "active"
    held = {p.name: p.read_bytes() for p in (active / "known-hosts").iterdir()}
    return (active / MARKER).read_bytes(), held


def installed(root: Path) -> Facts:
    """Read the tree currently named active without the library."""
    database = root / "active" / DATABASE
    held = outgoing(root)[1]
    gate = rows(database, _GATE)
    ledger = rows(database, DELETES), rows(database, TRIES)
    return Facts(rows(database, _IDENTITY), gate, *ledger, held)


def kept(root: Path) -> Kept:
    """Capture what a restoration must never touch outside the active tree."""
    inodes = ((root / WRITER).stat().st_ino, (root / GUARD).stat().st_ino)
    names = sorted(p.name for p in root.iterdir())
    return Kept(names, inodes, (root / KEPT).read_bytes())
