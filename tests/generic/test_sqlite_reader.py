#!/usr/bin/env python3
# Exercise reader setup failures against real SQLite handles with make check.
"""Reject missing query protection before inspecting journal state."""

import sqlite3
from contextlib import closing
from typing import override

import pytest

from compute_ops.core.state.schema import StateError
from compute_ops.core.state.sqlite_policy import configure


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


class _Rejected(sqlite3.Connection):
    """Report a binding unable to read back the close policy."""

    @override
    def getconfig(self, op: int, /) -> bool:
        """Leave all unrelated settings on the actual SQLite handle."""
        if op == sqlite3.SQLITE_DBCONFIG_NO_CKPT_ON_CLOSE:
            message = "checkpoint readback unsupported"
            raise sqlite3.NotSupportedError(message)
        return super().getconfig(op)


class _Ineffective(sqlite3.Connection):
    """Model a reader reporting that it did not retain the setting."""

    @override
    def getconfig(self, op: int, /) -> bool:
        """Return the failing value only for the required checkpoint guard."""
        if op == sqlite3.SQLITE_DBCONFIG_NO_CKPT_ON_CLOSE:
            return False
        return super().getconfig(op)


@pytest.mark.parametrize("factory", [_Rejected, _Ineffective])
def test_checkpoint_refused_before_sql(factory: type[sqlite3.Connection]) -> None:
    traced: list[str] = []
    with closing(sqlite3.connect(":memory:", factory=factory, autocommit=True)) as db:
        db.set_trace_callback(traced.append)
        with pytest.raises(StateError, match="checkpoint") as refused:
            configure(db, create=False, writable=False)
        assert not traced
        if factory is _Rejected:
            assert isinstance(refused.value.__cause__, sqlite3.NotSupportedError)
