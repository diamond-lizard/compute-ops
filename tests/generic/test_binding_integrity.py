#!/usr/bin/env python3
# Exercise enforced binding constraints in SQLite.
"""Direct SQL cannot discard the binding or its primary account."""

import sqlite3
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from state_support import ACCOUNT, PrivateWriter, observed, staged

from compute_ops.core.state.connections import connection
from compute_ops.core.state.database import change
from compute_ops.core.state.schema import create_schema

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    "statement",
    [
        "DELETE FROM binding",
        "UPDATE binding SET account_id = 'another'",
        "INSERT OR REPLACE INTO binding VALUES ('vast', 'another', 1)",
        "DELETE FROM installation",
    ],
)
def test_sql_cannot_discard_the_binding(tmp_path: Path, statement: str) -> None:
    path, owner, first = staged(tmp_path)
    with (
        pytest.raises(sqlite3.IntegrityError),
        change(path, owner, first, ACCOUNT) as db,
    ):
        db.execute(statement)
    assert observed(path) == first


def test_missing_primary_account_is_rejected_by_foreign_key(tmp_path: Path) -> None:
    path = tmp_path / "staged.sqlite"
    with connection(path, PrivateWriter(tmp_path), create=True) as db:
        create_schema(db)
        sql = "INSERT INTO installation VALUES (1, ?, 1, 'unknown')"
        with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
            db.execute(sql, (uuid4().hex,))
