#!/usr/bin/env python3
# Imported by the forced forget CLI tests: make the records contradict.
"""Each damage changes saved IDs of real records; nothing else is touched."""

from typing import TYPE_CHECKING

from restore_preflight_support import active_database, damage
from state_fixtures import viewed

if TYPE_CHECKING:
    from pathlib import Path

_RETIRING = "SELECT sql FROM sqlite_schema WHERE name = 'prevent_live_retirement'"


def wrong_record(root: Path, native: str = "8") -> None:
    """Give the instance record another ID."""
    sql = "UPDATE resource SET native_id = ? WHERE kind = 'instance'"
    damage(active_database(root), sql, native)


def wrong_key(root: Path, native: str = "8") -> None:
    """Give the host-key record another ID."""
    with viewed(root) as db:
        guard = str(db.execute(_RETIRING).fetchone()[0])
    database = active_database(root)
    damage(database, "DROP TRIGGER prevent_live_retirement")
    sql = "UPDATE pin_slot SET instance_id = ?"
    damage(database, sql, native, trigger="preserve_slot")
    damage(database, guard)


def wrong_attempt(root: Path, native: str = "8") -> None:
    """Give the rental attempt another ID."""
    sql = (
        "UPDATE attempt SET result_id = ?, candidate_id = NULL WHERE kind = 'instance'"
    )
    damage(active_database(root), sql, native)


def all_three(root: Path) -> None:
    """Make the three records name 7, 8 and 9."""
    wrong_record(root, "7")
    wrong_key(root, "8")
