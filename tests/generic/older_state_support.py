#!/usr/bin/env python3
# Give a closed current database an older schema version number, for refusal tests.
"""Refusals read the version only, so the catalog and rows stay current."""

import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


def mark_older(path: Path, version: int = 2) -> None:
    """Set the schema version of a closed database."""
    with closing(sqlite3.connect(path, autocommit=True)) as db:
        db.execute(f"PRAGMA user_version = {int(version)}")
