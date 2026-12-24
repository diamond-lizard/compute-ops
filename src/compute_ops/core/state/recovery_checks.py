#!/usr/bin/env python3
# Check the durable part of a restoration assessment before lifting the gate.
"""Provider observations may add blockers but cannot waive unfinished local work."""

from typing import TYPE_CHECKING

from compute_ops.core.state.readiness import readiness
from compute_ops.core.state.rental import MountLevel
from compute_ops.core.state.retired_volumes import retired_fresh_volumes
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.unresolved_attempts import unresolved
from compute_ops.core.state.unseen_instances import unseen_instances
from compute_ops.providers.base.identity import ResourceId, ResourceKind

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


def _require_seen(db: sqlite3.Connection) -> None:
    """Name each created instance which no provider read has shown."""
    named = "; ".join(
        f"instance {u.instance.provider}:{u.instance.native_id} (label {u.label})"
        for u in unseen_instances(db)
    )
    if named:
        message = f"Never seen since creation and may still be billing: {named}"
        raise StateError(message)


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
    _require_seen(db)
    rows = db.execute(
        "SELECT a.attempt_id FROM attempt a JOIN rental r USING (op_id) "
        "WHERE a.kind = 'instance' AND a.status = 'confirmed' AND a.gone_at IS NULL "
        "AND r.retained_at IS NULL",
    )
    for (attempt_id,) in rows:
        if not readiness(db, attempt_id).ready:
            message = "Incomplete historical readiness requires retention or removal"
            raise StateError(message)


def gone_records(
    db: sqlite3.Connection,
) -> frozenset[tuple[ResourceId, ResourceKind]]:
    """Name each still recorded resource whose own attempt was observed gone."""
    rows = db.execute(
        "SELECT s.provider, s.native_id, s.kind FROM resource s "
        "JOIN attempt a USING (attempt_id) WHERE a.gone_at IS NOT NULL",
    ).fetchall()
    return frozenset(
        (ResourceId(provider, native), ResourceKind(kind))
        for provider, native, kind in rows
    )


def has_exposure(db: sqlite3.Connection) -> bool:
    """Outstanding markers, stale records and left-over volumes need disclosure."""
    row = db.execute(
        "SELECT 1 FROM deletion WHERE resolved_at IS NULL "
        "UNION ALL SELECT 1 FROM delete_try WHERE effect_resolved_at IS NULL "
        "LIMIT 1",
    ).fetchone()
    stored = bool(gone_records(db) or retired_fresh_volumes(db))
    return row is not None or stored
