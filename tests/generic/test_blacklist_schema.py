#!/usr/bin/env python3
# Check that the blacklist table itself refuses bad rows.
"""Rows go straight to SQLite, past the typed values."""

import sqlite3
from typing import TYPE_CHECKING

import pytest
from state_support import staged

from compute_ops.core.state.connections import connection

if TYPE_CHECKING:
    from pathlib import Path

_INSERT = "INSERT INTO blacklist VALUES (?, ?, ?, ?, ?, ?, ?)"
_OPERATOR = ("vast", 1, 0, "operator", "reason", None, None)
_PROGRAM = ("vast", 2, 0, "program", "reason", "41", "")


@pytest.mark.parametrize(
    ("valid", "column", "value"),
    [
        (_OPERATOR, 0, ""),
        (_OPERATOR, 0, "a:b"),
        (_OPERATOR, 0, None),
        (_OPERATOR, 1, 0),
        (_OPERATOR, 1, -1),
        (_OPERATOR, 1, 1.5),
        (_OPERATOR, 1, None),
        (_OPERATOR, 2, -1),
        (_OPERATOR, 2, None),
        (_OPERATOR, 3, "someone"),
        (_OPERATOR, 4, ""),
        (_OPERATOR, 4, None),
        (_OPERATOR, 5, "41"),
        (_OPERATOR, 6, "said"),
        (_PROGRAM, 5, None),
        (_PROGRAM, 5, ""),
        (_PROGRAM, 6, None),
    ],
)
def test_the_table_rejects_a_bad_row(
    tmp_path: Path, valid: tuple[object, ...], column: int, value: object
) -> None:
    path, owner, _ = staged(tmp_path)
    bad = (*valid[:column], value, *valid[column + 1 :])
    with connection(path, owner) as db:
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(_INSERT, bad)
        db.execute(_INSERT, valid)


def test_the_table_holds_one_entry_per_provider_and_machine(tmp_path: Path) -> None:
    path, owner, _ = staged(tmp_path)
    with connection(path, owner) as db:
        db.execute(_INSERT, _OPERATOR)
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(_INSERT, _OPERATOR)
        db.execute(_INSERT, ("another", *_OPERATOR[1:]))
