#!/usr/bin/env python3
# Compare verified account evidence with immutable provisioning bindings.
"""Account identity is independent of credentials and the time of verification."""

import sqlite3
from dataclasses import dataclass

from vast_engine.identity import nonempty_text
from vast_engine.state.schema import MAX_INTEGER, StateError


@dataclass(frozen=True, slots=True)
class VerifiedAccount:
    """Provider evidence supplied by the caller, never inferred from local state."""

    provider: str
    account_id: str
    verified_at: int

    def __post_init__(self) -> None:
        """Check opaque identity fields and UTC microseconds before SQL affinity."""
        if ":" in nonempty_text(self.provider, "provider"):
            message = "Provider name cannot contain a colon"
            raise ValueError(message)
        nonempty_text(self.account_id, "account ID")
        _validate_time(self.verified_at)


def _validate_time(value: object) -> None:
    """Reject coercible values and out-of-range verification instants."""
    if isinstance(value, bool) or not isinstance(value, int):
        message = "Verification time must be integer microseconds"
        raise TypeError(message)
    if not 0 <= value <= MAX_INTEGER:
        message = "Verification time must fit a nonnegative SQLite integer"
        raise ValueError(message)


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
