#!/usr/bin/env python3
# Keep what is learned about a volume after its create was sent.
"""It belongs beside the accepted terms; the value is not a confirmed result."""

from typing import TYPE_CHECKING

from compute_ops.providers.base.identity import nonempty_text

if TYPE_CHECKING:
    import sqlite3


def store_named_id(db: sqlite3.Connection, attempt_id: str, native_id: str) -> None:
    """Keep the ID the create reply named, for every later proof to require."""
    nonempty_text(native_id, "named volume ID")
    db.execute(
        "UPDATE volume_terms SET named_id = ? WHERE attempt_id = ?",
        (native_id, attempt_id),
    )
