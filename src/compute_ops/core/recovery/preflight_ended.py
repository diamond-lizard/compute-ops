#!/usr/bin/env python3
# Find forgotten creations which an incoming state holds as recorded gone.
"""Current and archived rows are read by attempt ID alone; nothing is scanned."""

from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Iterable

    from compute_ops.core.recovery.preflight_types import CreateExposure

_ENDED: Final = tuple(
    "SELECT a.provider, a.label, a.result_id, r.attachment, "  # noqa: S608
    "r.existing_volume_id, t.attached_volume_id, t.fresh_attempt_id "
    f"FROM {kept}attempt a JOIN {kept}rental r ON r.op_id = a.op_id "
    f"JOIN {kept}instance_terms t ON t.attempt_id = a.attempt_id "
    "WHERE a.attempt_id = ? AND a.kind = 'instance' "
    "AND a.status = 'confirmed' AND a.gone_at IS NOT NULL"
    for kept in ("", "history_")
)
_ACCOUNT: Final = "SELECT account_id FROM binding WHERE provider = ?"


def _link(create: CreateExposure) -> tuple[str, str | None, str | None]:
    """Spell the storage link as its mode, volume ID and fresh attempt ID."""
    link = create.volume
    if link is None:
        return "none", None, None
    volume = None if link.volume is None else link.volume.native_id
    fresh = None if link.fresh is None else link.fresh.attempt_id
    return link.mode.value, volume, fresh


def _holds(db: sqlite3.Connection, create: CreateExposure) -> bool:
    attempt = create.attempt
    found = (db.execute(q, (attempt.attempt_id,)).fetchone() for q in _ENDED)
    row = next((row for row in found if row is not None), None)
    if row is None:
        return False
    provider, label, native, mode, existing, attached, fresh = row
    volume = existing if mode == "existing" else attached
    bound = db.execute(_ACCOUNT, (provider,)).fetchone()
    return (
        (provider, label, native)
        == (attempt.provider, attempt.label, attempt.result_id)
        and (mode, None if mode == "none" else volume, fresh) == _link(create)
        and bound == (create.account,)
    )


def ended_matches(
    db: sqlite3.Connection, creates: Iterable[CreateExposure]
) -> frozenset[str]:
    """Return the IDs of those creations the state holds as ended, not lost."""
    return frozenset(c.attempt.attempt_id for c in creates if _holds(db, c))
