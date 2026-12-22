#!/usr/bin/env python3
# Check the durable part of a restoration assessment before lifting the gate.
"""Provider observations may add blockers but cannot waive unfinished local work."""

from typing import TYPE_CHECKING

from compute_ops.core.state.readiness import readiness
from compute_ops.core.state.rental import MountLevel
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.unresolved_attempts import unresolved

if TYPE_CHECKING:
    import sqlite3


def readiness_gaps(db: sqlite3.Connection, attempt_id: str) -> tuple[str, ...]:
    """Name the historical evidence a confirmed instance never completed."""
    facts = readiness(db, attempt_id)
    mounted = facts.volume is None or (
        facts.mount_at is not None
        and facts.achieved in (facts.required, MountLevel.EXACT)
    )
    gaps = (
        ("SSH readiness", facts.ssh_at is None),
        ("host-key pin", facts.pin_at is None),
        ("volume mount verification", not mounted),
    )
    return tuple(name for name, missing in gaps if missing)


def require_settled(db: sqlite3.Connection) -> None:
    """Reject incomplete operations, including newly interrupted recovery work."""
    pending = db.execute(
        "SELECT 1 FROM operation WHERE disposition IN ('open', 'unresolved') "
        "UNION ALL SELECT 1 FROM rental WHERE "
        "cleanup_policy IN ('eligible','required') "
        "OR volume_cleanup IN ('conditional','required') "
        "UNION ALL SELECT 1 FROM deletion WHERE outcome = 'pending' "
        "AND retired_at IS NULL AND resolved_at IS NULL "
        "UNION ALL SELECT 1 FROM pin_write "
        "UNION ALL SELECT 1 FROM pin_slot WHERE state = 'removing' LIMIT 1",
    ).fetchone()
    if pending or unresolved(db):
        message = "Unfinished work or unresolved creation blocks recovery"
        raise StateError(message)
    rows = db.execute(
        "SELECT a.attempt_id FROM attempt a JOIN rental r USING (op_id) "
        "WHERE a.kind = 'instance' AND a.status = 'confirmed' AND a.gone_at IS NULL "
        "AND r.retained_at IS NULL",
    )
    for (attempt_id,) in rows:
        if not readiness(db, attempt_id).ready:
            message = "Incomplete historical readiness requires retention or removal"
            raise StateError(message)


def has_exposure(db: sqlite3.Connection) -> bool:
    """Outstanding markers, stale records and stranded volumes require disclosure."""
    row = db.execute(
        "SELECT 1 FROM deletion WHERE resolved_at IS NULL "
        "UNION ALL SELECT 1 FROM delete_try WHERE effect_resolved_at IS NULL "
        "UNION ALL SELECT 1 FROM resource s JOIN attempt a USING (attempt_id) "
        "JOIN rental r ON r.op_id = a.op_id WHERE a.gone_at IS NOT NULL "
        "OR (a.kind = 'volume' AND r.volume_cleanup = 'retired') LIMIT 1",
    ).fetchone()
    return row is not None
