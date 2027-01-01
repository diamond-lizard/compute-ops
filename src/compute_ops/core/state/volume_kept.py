#!/usr/bin/env python3
# Imported where a rental stops deleting its fresh volume: record that it is kept.
"""A kept volume is over for cleanup: only an explicit destroy deletes it.

Its rental says ``retired`` for the volume while the rental itself is not
retired. A restoration, which retires the rental, turns that into ``settled``, so
exactly one of the two columns says ``retired`` for a volume kept for good.
"""

from typing import TYPE_CHECKING, Final

from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    import sqlite3

# A destroyed volume is marked gone or has no record; a forgotten one has none.
_KEPT: Final = (
    "SELECT a.provider, a.result_id FROM attempt a JOIN rental r USING (op_id) "
    "JOIN resource s ON s.attempt_id = a.attempt_id "
    "WHERE a.kind = 'volume' AND a.gone_at IS NULL AND r.attachment = 'fresh' "
    "AND (r.volume_cleanup = 'retired') <> (r.cleanup_policy = 'retired')"
)


def retire_volume_delete(db: sqlite3.Connection, op_id: str, at: int) -> None:
    """Retire a volume delete left pending, so an explicit one can start."""
    db.execute(
        "UPDATE deletion SET retired_at = ?, changed_at = ? WHERE op_id = ? "
        "AND kind = 'volume' AND outcome = 'pending' "
        "AND retired_at IS NULL AND resolved_at IS NULL",
        (at, at, op_id),
    )


def released_label(db: sqlite3.Connection, op_id: str) -> str | None:
    """Return the label of a released instance attempt, its fate unknown, or None."""
    row = db.execute(
        "SELECT label FROM attempt WHERE op_id = ? AND kind = 'instance' "
        "AND status = 'released'",
        (op_id,),
    ).fetchone()
    return None if row is None else row[0]


def volumes_kept_for_good(db: sqlite3.Connection) -> tuple[ResourceId, ...]:
    """Name each volume kept for good which is not destroyed or forgotten."""
    rows = db.execute(_KEPT).fetchall()
    return tuple(ResourceId(provider, native) for provider, native in rows)


def keep_volume(db: sqlite3.Connection, op_id: str, at: int) -> None:
    """Keep the rental's fresh volume for good, in the caller's transaction.

    A rental which only attached a volume, or whose volume is already settled,
    is left as it is. The instance's cleanup is untouched.
    """
    changed = db.execute(
        "UPDATE rental SET volume_cleanup = 'retired' WHERE op_id = ? "
        "AND attachment = 'fresh' AND volume_cleanup IN ('conditional', 'required')",
        (op_id,),
    ).rowcount
    if changed:
        retire_volume_delete(db, op_id, at)
