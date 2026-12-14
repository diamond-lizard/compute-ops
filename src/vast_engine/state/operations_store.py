#!/usr/bin/env python3
# Keep a rental and its immutable recovery settings across individual dispatches.
"""Local operation creation and failure dispositions, without provider I/O."""

import sqlite3
from uuid import uuid4

from vast_engine.state.cleanup_progress import advance_failure
from vast_engine.state.cleanup_state import cleanup_state
from vast_engine.state.rental import Rental
from vast_engine.state.schema import StateError
from vast_engine.state.transactions import stamp
from vast_engine.state.values import checked_integer


def allocate_id(db: sqlite3.Connection) -> str:
    """Reject even an accidental reuse of a live, released or archived identity."""
    candidate = uuid4().hex
    found = db.execute(
        "SELECT 1 FROM operation WHERE op_id = ?1 "
        "UNION ALL SELECT 1 FROM attempt WHERE attempt_id = ?1 "
        "UNION ALL SELECT 1 FROM attempt_release WHERE attempt_id = ?1 "
        "UNION ALL SELECT 1 FROM deletion WHERE delete_id = ?1 "
        "UNION ALL SELECT 1 FROM history_operation WHERE op_id = ?1 "
        "UNION ALL SELECT 1 FROM history_attempt WHERE attempt_id = ?1 "
        "UNION ALL SELECT 1 FROM history_deletion WHERE delete_id = ?1",
        (candidate,),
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
        "INSERT INTO rental (op_id, label_prefix, attachment, existing_volume_id, "
        "mount_path, required_level, mount_timeout_s, readiness_timeout_s, "
        "cleanup_limit, cleanup_wait_s, create_limit, cleanup_policy, volume_cleanup) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'eligible', ?)",
        (
            op_id,
            policy.prefix,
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
    """Close a failed create or keep the fresh storage obligation."""
    active = db.execute(
        "SELECT 1 FROM rental JOIN operation USING (op_id) "
        "JOIN installation ON origin_installation = installation_id "
        "WHERE op_id = ? AND cleanup_policy <> 'retired' AND retained_at IS NULL",
        (op_id,),
    ).fetchone()
    if active:
        advance_failure(db, cleanup_state(db, op_id), at)
