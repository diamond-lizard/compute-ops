#!/usr/bin/env python3
# Bind short SQLite writes to the identities reserved by the operation owner.
"""Keep allocation and publication collision checks identical across all ledgers."""

import re
import sqlite3
from dataclasses import dataclass
from uuid import uuid4

from vast_engine.state.schema import StateError
from vast_engine.state.transactions import Stamp


def lock_name(op_id: str) -> str:
    """Reject noncanonical stored IDs before constructing a single path component."""
    if not re.fullmatch(r"[0-9a-f]{12}4[0-9a-f]{3}[89ab][0-9a-f]{15}", op_id):
        message = "Invalid operation identity"
        raise StateError(message)
    return f"{op_id}.lock"


def allocate_id(db: sqlite3.Connection) -> str:
    """Allocate a local identity outside all operational and historical keys."""
    return _unused(db, uuid4().hex)


def _unused(db: sqlite3.Connection, candidate: str) -> str:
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


@dataclass(frozen=True, slots=True)
class Reservation:
    """One candidate for the first write, before any dependent IDs are allocated."""

    db: sqlite3.Connection
    op_id: str

    def unused(self) -> str:
        """Recheck the exact pre-locked ID inside the publication transaction."""
        lock_name(self.op_id)
        return _unused(self.db, self.op_id)


@dataclass(frozen=True, slots=True)
class RecoveryApproval:
    """Identify the delete and interactive decision retained by this execution."""

    delete_id: str
    observed: Stamp


@dataclass(frozen=True, slots=True)
class Coverage:
    """Execution and linked transition identities covered for this transaction."""

    db: sqlite3.Connection
    held: frozenset[str]
    approval: RecoveryApproval | None = None

    def require(self, op_id: str) -> None:
        """Refuse an effect outside the set locked before the transaction."""
        if op_id not in self.held:
            message = "Missing operation lock for this transition"
            raise StateError(message)
