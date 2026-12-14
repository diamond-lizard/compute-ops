#!/usr/bin/env python3
# Exercise reader setup failures against real SQLite handles with make check.
"""Reject missing query protection before inspecting journal state."""

import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING

import pytest
from installation_support import install

from vast_engine.state.installation import installation
from vast_engine.state.installation_guard import installation_guard
from vast_engine.state.layout import Status, inspect_layout
from vast_engine.state.schema import StateError
from vast_engine.state.sqlite_policy import configure
from vast_engine.state.sqlite_runtime import admission

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path


def test_reader_protection_precedes_journal_inspection() -> None:
    inspected: list[str] = []

    def ignore_setting(
        action: int,
        name: str | None,
        value: str | None,
        _database: str | None,
        _source: str | None,
    ) -> int:
        if action != sqlite3.SQLITE_PRAGMA or name is None:
            return sqlite3.SQLITE_OK
        inspected.append(name)
        if name == "query_only" and value is not None:
            return sqlite3.SQLITE_IGNORE
        return sqlite3.SQLITE_OK

    with closing(sqlite3.connect(":memory:", autocommit=True)) as db:
        db.set_authorizer(ignore_setting)
        with pytest.raises(StateError, match="query-only"):
            configure(db, create=False, writable=False)
        assert db.getconfig(sqlite3.SQLITE_DBCONFIG_NO_CKPT_ON_CLOSE)
        assert "journal_mode" not in inspected


def test_refusal_preserves_non_authoritative_layout(tmp_path: Path) -> None:
    expected = install(tmp_path)
    observed: list[bytes | None] = []

    def inspect_pin() -> Iterator[None]:
        with installation(tmp_path) as tree:
            observed.append(tree.pin(1))
            yield

    def reject() -> None:
        message = "Unsupported runtime"
        raise StateError(message)

    guarded = admission(reject, inspect_pin)
    with pytest.raises(StateError, match="Unsupported"), guarded():
        pytest.fail("granted managed access")
    assert not observed
    with installation_guard(tmp_path) as guard:
        layout = inspect_layout(guard)
        assert layout.status is Status.MANAGED
        assert layout.active == expected.installation_id
