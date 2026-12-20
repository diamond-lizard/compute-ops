#!/usr/bin/env python3
# Compare verified account evidence with immutable provisioning bindings.
"""Account identity is independent of credentials and the time of verification."""

from collections.abc import Callable
from typing import TYPE_CHECKING

from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import nonempty_text
from compute_ops.providers.base.verified_account import VerifiedAccount

if TYPE_CHECKING:
    import sqlite3


type VerifyOwner = Callable[[], VerifiedAccount | None]


def require_proof(proof: VerifiedAccount | None) -> VerifiedAccount:
    """Reject unavailable account verification before creating or changing state."""
    if proof is None:
        message = "Verify the provider account before writing state"
        raise StateError(message)
    return proof


def account_id(db: sqlite3.Connection, provider: str) -> str | None:
    """Look up a recorded identity without granting authority or creating one."""
    row = db.execute(
        "SELECT account_id FROM binding WHERE provider = ?",
        (provider,),
    ).fetchone()
    return None if row is None else nonempty_text(row[0], "account ID")


def verify_account(db: sqlite3.Connection, proof: VerifiedAccount) -> None:
    """Require a current identity match, including after a consent pause."""
    if account_id(db, proof.provider) != proof.account_id:
        message = "Account binding mismatch; verify credentials and state directory"
        raise StateError(message)


def bind(db: sqlite3.Connection, proof: VerifiedAccount) -> None:
    """Insert a first binding or confirm an identical one without rewriting it."""
    cursor = db.execute(
        "INSERT INTO binding(provider, account_id, verified_at) VALUES (?, ?, ?) "
        "ON CONFLICT(provider) DO NOTHING",
        (proof.provider, proof.account_id, proof.verified_at),
    )
    if not cursor.rowcount:
        verify_account(db, proof)
