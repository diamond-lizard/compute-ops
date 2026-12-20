#!/usr/bin/env python3
# Keep a rental and its immutable recovery settings across individual dispatches.
"""Local operation creation and failure dispositions, without provider I/O."""

from typing import TYPE_CHECKING

from compute_ops.core.state.cleanup_progress import advance_failure
from compute_ops.core.state.cleanup_state import cleanup_state
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import stamp
from compute_ops.core.state.values import checked_integer

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.operation_ids import OperationIds
    from compute_ops.core.state.rental import Rental


def open_rental(slot: OperationIds, provider: str, policy: Rental, at: int) -> None:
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
    db = slot.db
    op_id = slot.unused()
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
