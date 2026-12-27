#!/usr/bin/env python3
# Imported where a failed read may mean a damaged value or only a failing system.
"""SQLite reports its own failures with a code; Python's decoding errors have none."""

import sqlite3


def system_failure(error: sqlite3.Error) -> bool:
    """Say whether a lock, the disk or the like failed rather than a stored value."""
    code = getattr(error, "sqlite_errorcode", 0)
    return isinstance(error, sqlite3.OperationalError) and bool(code)
