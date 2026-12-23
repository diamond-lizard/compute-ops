#!/usr/bin/env python3
# Keep an unproven resource ID on the attempt that may have created it.
"""The first candidate stays; a candidate is never a confirmed resource."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import sqlite3


def keep_candidate(
    db: sqlite3.Connection, attempt_id: str, candidate_id: str | None
) -> None:
    """Record the candidate, if there is one and the attempt has none yet."""
    db.execute(
        "UPDATE attempt SET candidate_id = ?1 WHERE attempt_id = ?2 "
        "AND candidate_id IS NULL AND ?1 IS NOT NULL",
        (candidate_id, attempt_id),
    )
