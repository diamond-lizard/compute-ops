#!/usr/bin/env python3
# Keep a rental and its immutable recovery settings across individual dispatches.
"""Local operation creation and failure dispositions, without provider I/O."""

import sqlite3
from uuid import uuid4

from vast_engine.state.rental import Rental
from vast_engine.state.schema import StateError
from vast_engine.state.transactions import stamp
from vast_engine.state.values import checked_integer


def allocate_id(db: sqlite3.Connection) -> str:
    """Reject even an accidental reuse of an operational or released identity."""
    candidate = uuid4().hex
    found = db.execute(
        "SELECT 1 FROM operation WHERE op_id = ? "
        "UNION ALL SELECT 1 FROM attempt WHERE attempt_id = ? "
        "UNION ALL SELECT 1 FROM attempt_release WHERE attempt_id = ? "
        "UNION ALL SELECT 1 FROM deletion WHERE delete_id = ?",
        (candidate, candidate, candidate, candidate),
    ).fetchone()
    if found:
        message = "Local identifier collision; no request authorized"
        raise StateError(message)
    return candidate


def open_rental(db: sqlite3.Connection, provider: str, policy: Rental, at: int) -> str:
    """Insert the parent and its recovery contract alongside the first attempt."""
    checked_integer(at)
    mount = policy.attachment
    existing = mount.existing if mount else None
    if existing is not None and existing.provider != provider:
        message = "The existing volume belongs to another provider"
        raise StateError(message)
    mode = "none"
    if mount is not None:
        mode = "existing" if existing is not None else "fresh"
    stage = "volume_create" if mode == "fresh" else "instance_create"
    op_id = allocate_id(db)
    db.execute(
        "INSERT INTO operation (op_id, provider, origin_installation, purpose, "
        "stage, disposition, started_at, changed_at) "
        "VALUES (?, ?, ?, 'rental', ?, 'open', ?, ?)",
        (op_id, provider, stamp(db).installation_id, stage, at, at),
    )
    db.execute(
        "INSERT INTO rental (op_id, attachment, existing_volume_id, mount_path, "
        "required_level, mount_timeout_s, readiness_timeout_s, cleanup_limit, "
        "cleanup_wait_s, create_limit, cleanup_policy, volume_cleanup) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'eligible', ?)",
        (
            op_id,
            mode,
            existing.native_id if existing else None,
            mount.path if mount else None,
            mount.level.value if mount else None,
            mount.timeout_s if mount else None,
            policy.readiness_timeout_s,
            policy.cleanup_limit,
            policy.cleanup_wait_s,
            policy.create_limit,
            "conditional" if mode == "fresh" else "none",
        ),
    )
    return op_id


def finish_failed_create(db: sqlite3.Connection, op_id: str, at: int) -> None:
    """Close a failed create unless it left fresh storage requiring cleanup."""
    pending = db.execute(
        "SELECT 1 FROM attempt JOIN rental USING (op_id) WHERE op_id = ? "
        "AND kind = 'volume' AND status = 'confirmed' "
        "AND volume_cleanup IN ('conditional', 'required')",
        (op_id,),
    ).fetchone()
    cleanup = "required" if pending else "settled"
    db.execute(
        "UPDATE rental SET retry_attempt_id = NULL, cleanup_policy = ?, "
        "volume_cleanup = CASE WHEN volume_cleanup = 'conditional' THEN ? "
        "ELSE volume_cleanup END WHERE op_id = ? AND cleanup_policy <> 'retired'",
        (cleanup, cleanup, op_id),
    )
    db.execute(
        "UPDATE operation SET stage = ?, disposition = ?, changed_at = ?, "
        "ended_at = ? WHERE op_id = ? AND disposition <> 'retired'",
        (
            "cleanup_volume" if pending else "completion",
            "unresolved" if pending else "failed",
            at,
            None if pending else at,
            op_id,
        ),
    )
