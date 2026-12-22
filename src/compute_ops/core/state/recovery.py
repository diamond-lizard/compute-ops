#!/usr/bin/env python3
# Query the durable gate without consulting, refreshing or mutating provider state.
"""Only the current installation determines whether recovery remains mandatory."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import Stamp, stamp

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(frozen=True, slots=True)
class AccountChange:
    """A separately accepted change rechecked against the incoming account."""

    old_account: str
    incoming: VerifiedAccount
    acknowledged_at: int


@dataclass(frozen=True, slots=True)
class RestoreReceipt:
    """Approved installation facts from preflight, not raw provider diagnostics."""

    snapshot_id: str
    installed_at: int
    inspection_gap: str | None = None
    progress_loss_ack_at: int | None = None
    changes: tuple[AccountChange, ...] = ()


@dataclass(frozen=True, slots=True)
class Recovery:
    """The installed snapshot, its current revision and outgoing inspection limits."""

    current: Stamp
    snapshot_id: str
    installed_at: int
    inspection_gap: str | None
    progress_loss_ack_at: int | None


def pending_recovery(db: sqlite3.Connection) -> Recovery | None:
    """Inspect the gate without replaying retirement, acquisition or remediation."""
    row = db.execute(
        "SELECT snapshot_id, installed_at, inspection_gap, progress_loss_ack_at "
        "FROM pending_recovery",
    ).fetchone()
    if row is None:
        return None
    return Recovery(stamp(db), row[0], row[1], row[2], row[3])


def recovery_completed(db: sqlite3.Connection) -> bool:
    """Tell whether the current installation durably finished its restoration."""
    row = db.execute(
        "SELECT 1 FROM restoration JOIN installation USING (installation_id) "
        "WHERE completed_at IS NOT NULL",
    ).fetchone()
    return row is not None


def require_recovery(db: sqlite3.Connection) -> Recovery:
    """Refuse a resume or exceptional retention outside the installed recovery."""
    pending = pending_recovery(db)
    if pending is None:
        message = "No incomplete restoration to resume"
        raise StateError(message)
    return pending


def require_normal(db: sqlite3.Connection) -> None:
    """Block ordinary writes while explicit restoration repair is required."""
    if pending_recovery(db) is not None:
        message = "Restoration recovery is active; resolve blockers and resume"
        raise StateError(message)
