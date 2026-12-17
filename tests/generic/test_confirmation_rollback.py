#!/usr/bin/env python3
# Exercise rollback after inserting a resource during confirmation.
"""The trigger failure must leave no resource, slot or readiness rows."""

import sqlite3
from typing import TYPE_CHECKING

import pytest
from attempt_support import INSTANCE, POLICY, identified, prepared
from state_support import ACCOUNT, new_id, observed, staged

from vast_engine.state.confirmation import confirm
from vast_engine.state.database import change, snapshot
from vast_engine.state.dispatch import start_rental
from vast_engine.state.unresolved_attempts import unresolved

if TYPE_CHECKING:
    from pathlib import Path

    from vast_engine.state.attempts import Attempt


def interrupt_confirmation(db: sqlite3.Connection, sent: Attempt) -> None:
    """Raise from SQLite only after inserting the resource but before confirmation."""
    db.execute(
        "CREATE TEMP TRIGGER interrupt BEFORE UPDATE OF status ON attempt "
        "WHEN NEW.status = 'confirmed' AND EXISTS (SELECT 1 FROM resource) "
        "BEGIN SELECT RAISE(ABORT, 'after insert'); END",
    )
    confirm(db, ACCOUNT, identified(sent, "1", 2))


def test_confirmation_failure_rolls_back_resource_and_slot(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    with change(path, owner, first, ACCOUNT) as db:
        sent = start_rental(new_id(db), ACCOUNT, POLICY, prepared(INSTANCE), 1)
    current = observed(path)
    with (
        pytest.raises(sqlite3.IntegrityError, match="after insert"),
        change(path, owner, current, ACCOUNT) as db,
    ):
        interrupt_confirmation(db, sent)
    assert observed(path) == current
    with snapshot(path) as db:
        assert unresolved(db) == (sent.attempt_id,)
        assert db.execute("SELECT * FROM resource").fetchall() == []
        assert db.execute("SELECT * FROM pin_slot").fetchall() == []
        assert db.execute("SELECT * FROM readiness").fetchall() == []
