#!/usr/bin/env python3
# Keep an unproven resource ID on the attempt that may have created it.
"""The first candidate stays; a candidate is never a confirmed resource."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.state.release_evidence import Release, ReleaseReason

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Iterator

_RELEASED: Final = (
    "SELECT attempt_id, released_at, reason FROM attempt_release "
    "WHERE provider = ? AND kind = ? AND candidate_id = ?"
)

_OWNED: Final = (
    "SELECT 1 FROM attempt WHERE provider = ?1 AND kind = ?2 AND result_id = ?3 "
    "AND status = 'confirmed' AND attempt_id <> ?4 UNION ALL "
    "SELECT 1 FROM history_attempt WHERE provider = ?1 AND kind = ?2 "
    "AND result_id = ?3 AND status = 'confirmed' AND attempt_id <> ?4 LIMIT 1"
)


def owned_elsewhere(
    db: sqlite3.Connection,
    attempt_id: str,
    provider: str,
    kind: str,
    native_id: str | None,
) -> bool:
    """Say whether another attempt, live or archived, is confirmed with this ID."""
    # Every report reads its attempts; only a candidate may search the archive.
    if native_id is None:
        return False
    found = db.execute(_OWNED, (provider, kind, native_id, attempt_id))
    return found.fetchone() is not None


def released_candidates(
    db: sqlite3.Connection, provider: str, kind: str, native_id: str
) -> Iterator[Release]:
    """Find releases with this unproven ID which no other attempt is confirmed with."""
    rows = db.execute(_RELEASED, (provider, kind, native_id)).fetchall()
    for attempt_id, released_at, reason in rows:
        if not owned_elsewhere(db, attempt_id, provider, kind, native_id):
            yield Release(attempt_id, released_at, ReleaseReason(reason))


def keep_candidate(
    db: sqlite3.Connection, attempt_id: str, candidate_id: str | None
) -> None:
    """Record the candidate, if there is one and the attempt has none yet."""
    db.execute(
        "UPDATE attempt SET candidate_id = ?1 WHERE attempt_id = ?2 "
        "AND candidate_id IS NULL AND ?1 IS NOT NULL",
        (candidate_id, attempt_id),
    )
