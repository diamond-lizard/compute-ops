#!/usr/bin/env python3
# Build real disposable installations holding known unsafe creations.
"""Damage is done to one logical row of the disposable copy, never to the code."""

import sqlite3
from contextlib import closing, contextmanager
from typing import TYPE_CHECKING

from attempt_support import FRESH
from rental_fixtures import running
from state_fixtures import bind

from compute_ops.core.recovery.preflight_outgoing import capture_outgoing
from compute_ops.core.state.installation_files import DATABASE
from compute_ops.core.state.locks import writer

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from rental_fixtures import Execution

    from compute_ops.core.recovery.preflight_gap_types import GapReason, GapSection
    from compute_ops.core.recovery.preflight_types import Outgoing
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.state.layout import Status


@contextmanager
def fresh_unclear(parent: Path) -> Iterator[tuple[Execution, Attempt]]:
    """Hold the writer over an unclear instance on a confirmed fresh volume."""
    bound = bind(parent)
    with running(bound, FRESH) as execution:
        volume = execution.attempt
        execution.confirm("vol-fresh")
        execution.dispatch_instance()
        execution.unclear()
        yield execution, volume


def damage(database: Path, sql: str, *values: str, trigger: str | None = None) -> None:
    """Run one raw statement with constraints off on the disposable database.

    A named trigger is dropped for the statement and restored from its stored
    SQL, so the catalog is exactly as before afterwards.
    """
    with closing(sqlite3.connect(database, autocommit=True)) as db:
        db.execute("PRAGMA foreign_keys = OFF")
        stored = None
        if trigger is not None:
            query = "SELECT sql FROM sqlite_schema WHERE name = ?"
            stored = db.execute(query, (trigger,)).fetchone()[0]
            db.execute(f"DROP TRIGGER {trigger}")
        db.execute(sql, values)
        if stored is not None:
            db.execute(stored)


def active_database(root: Path) -> Path:
    """Return the managed database file of an installed root."""
    return root / "active" / DATABASE


def seen(root: Path) -> Outgoing:
    """Capture the outgoing tree under a fresh writer of the root."""
    with writer(root) as owner:
        return capture_outgoing(owner)


def only_gap(root: Path, expected: Status) -> tuple[GapSection, GapReason, Path]:
    """Return the one gap of a tree whose namespace status is as expected."""
    outgoing = seen(root)
    assert outgoing.status is expected
    (gap,) = outgoing.exposure.gaps
    return gap.section, gap.reason, gap.path
