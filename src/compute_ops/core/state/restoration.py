#!/usr/bin/env python3
# Prepare a private, validated snapshot copy before installation publication.
"""Replace local authority, never provider facts, in a single staging transaction."""

from typing import TYPE_CHECKING
from uuid import uuid4

from compute_ops.core.state.bindings import verify_account
from compute_ops.core.state.database_identity import require_staging
from compute_ops.core.state.recovery import Recovery, RestoreReceipt, require_recovery
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import Stamp, atomic, inspect_state
from compute_ops.core.state.values import checked_integer
from compute_ops.providers.base.identity import nonempty_text

if TYPE_CHECKING:
    import sqlite3


def _retire(db: sqlite3.Connection, installation: str, at: int) -> None:
    db.execute("UPDATE deletion SET retired_at = ? WHERE retired_at IS NULL", (at,))
    db.execute(
        "UPDATE rental SET cleanup_policy = 'retired', retry_attempt_id = NULL, "
        # A volume kept for good stays told apart: see volume_kept.
        "volume_cleanup = CASE WHEN attachment <> 'fresh' "
        "OR cleanup_policy = 'retired' THEN volume_cleanup "
        "WHEN volume_cleanup = 'retired' THEN 'settled' ELSE 'retired' END "
        "WHERE cleanup_policy IN ('eligible', 'required') "
        "OR EXISTS (SELECT 1 FROM attempt a WHERE a.op_id = rental.op_id "
        "AND a.status IN ('unconfirmed', 'unclear'))",
    )
    db.execute(
        "UPDATE operation SET disposition = 'retired', ended_at = ?, changed_at = ? "
        "WHERE disposition IN ('open', 'unresolved')",
        (at, at),
    )
    db.execute(
        "INSERT INTO retired_pin_write SELECT ?, p.* FROM pin_write p",
        (installation,),
    )
    db.execute("DELETE FROM pin_write")


def stage_recovery(
    db: sqlite3.Connection,
    expected: Stamp,
    receipt: RestoreReceipt,
) -> Recovery:
    """Prepare a new installation, never used by resume or on the source backup."""
    require_staging(db)
    installation = uuid4().hex
    at = checked_integer(receipt.installed_at)
    nonempty_text(receipt.snapshot_id, "snapshot ID")
    if receipt.progress_loss_ack_at is not None:
        checked_integer(receipt.progress_loss_ack_at)
    with atomic(db, write=True):
        if inspect_state(db) != expected or installation == expected.installation_id:
            message = "Snapshot changed or installation identity reused"
            raise StateError(message)
        db.execute(
            "UPDATE installation SET installation_id = ?, revision = 1",
            (installation,),
        )
        db.execute(
            "INSERT INTO restoration (installation_id, snapshot_id, installed_at, "
            "inspection_gap, progress_loss_ack_at) VALUES (?, ?, ?, ?, ?)",
            (
                installation,
                receipt.snapshot_id,
                at,
                receipt.inspection_gap,
                receipt.progress_loss_ack_at,
            ),
        )
        for change in receipt.changes:
            incoming = change.incoming
            verify_account(db, incoming)
            db.execute(
                "INSERT INTO account_change VALUES (?, ?, ?, ?, ?)",
                (
                    installation,
                    incoming.provider,
                    change.old_account,
                    incoming.account_id,
                    checked_integer(change.acknowledged_at),
                ),
            )
        _retire(db, installation, at)
        return require_recovery(db)
