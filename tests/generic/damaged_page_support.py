#!/usr/bin/env python3
# Imported by the tests of state which is damaged past its catalog and binding.
"""Destroy one table's first page in a closed database, and nothing else."""

import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


def tear_table(path: Path, table: str) -> None:
    """Zero the root pages of ``table`` and its indexes, whichever a query reads.

    Opening still passes its catalog and binding checks.
    """
    with closing(sqlite3.connect(path, autocommit=True)) as db:
        query = "SELECT rootpage FROM sqlite_schema WHERE tbl_name = ? AND rootpage > 0"
        pages = [row[0] for row in db.execute(query, (table,))]
        size = db.execute("PRAGMA page_size").fetchone()[0]
    with path.open("r+b") as database:
        for page in pages:
            database.seek((page - 1) * size)
            database.write(bytes(size))
