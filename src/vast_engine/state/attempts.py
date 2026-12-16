#!/usr/bin/env python3
# Inspect durable attempts or retain uncertainty after a possible dispatch.
"""A lookup without a reliable match never proves a refusal."""

import sqlite3
from dataclasses import dataclass
from enum import StrEnum

from vast_engine.identity import ResourceKind
from vast_engine.state.bindings import VerifiedAccount, verify_account
from vast_engine.state.recovery import require_normal
from vast_engine.state.schema import StateError
from vast_engine.state.term_reads import read_terms
from vast_engine.state.terms import Quote
from vast_engine.state.values import checked_integer


class AttemptStatus(StrEnum):
    """Creation evidence, independent of startup readiness."""

    UNCONFIRMED = "unconfirmed"
    UNCLEAR = "unclear"
    CONFIRMED = "confirmed"
    ABANDONED = "abandoned"
    RELEASED = "released"


@dataclass(frozen=True, slots=True)
class Attempt:
    """One dispatch with its original terms and complete discovery label."""

    attempt_id: str
    op_id: str
    provider: str
    label: str
    status: AttemptStatus
    quote: Quote
    candidate_id: str | None
    result_id: str | None


def read_attempt(db: sqlite3.Connection, attempt_id: str) -> Attempt:
    """Read operational evidence by stable local ID, never by label prefix."""
    row = db.execute(
        "SELECT op_id, provider, label, status, handle, currency, kind, "
        "candidate_id, result_id FROM attempt WHERE attempt_id = ?",
        (attempt_id,),
    ).fetchone()
    if row is None:
        message = "Unknown operational attempt"
        raise StateError(message)
    terms = read_terms(db, attempt_id, ResourceKind(row[6]))
    quote = Quote(row[4], row[5], terms)
    status = AttemptStatus(row[3])
    return Attempt(attempt_id, row[0], row[1], row[2], status, quote, row[7], row[8])


def authorize(db: sqlite3.Connection, proof: VerifiedAccount, provider: str) -> None:
    """Require a caller-owned transaction and the attempt's verified account."""
    if not db.in_transaction or provider != proof.provider:
        message = "Expected a transaction for the verified provider"
        raise StateError(message)
    verify_account(db, proof)


def unresolved(db: sqlite3.Connection) -> tuple[str, ...]:
    """Find blocking attempts across all bound providers and both resource kinds."""
    rows = db.execute(
        "SELECT attempt_id FROM attempt WHERE status IN ('unconfirmed', 'unclear') "
        "ORDER BY created_at, attempt_id",
    )
    return tuple(row[0] for row in rows)


def mark_unclear(
    db: sqlite3.Connection,
    proof: VerifiedAccount,
    attempt_id: str,
    at: int,
) -> None:
    """Retain the possible charge after an ambiguous reply; never retry it."""
    require_normal(db)
    attempt = read_attempt(db, attempt_id)
    authorize(db, proof, attempt.provider)
    if attempt.status is AttemptStatus.UNCLEAR:
        return
    if attempt.status is not AttemptStatus.UNCONFIRMED:
        message = "Cannot reopen a settled attempt"
        raise StateError(message)
    db.execute(
        "UPDATE attempt SET status = 'unclear', changed_at = ? WHERE attempt_id = ?",
        (checked_integer(at), attempt_id),
    )
    db.execute(
        "UPDATE operation SET stage = 'lookup', disposition = 'unresolved', "
        "changed_at = ? WHERE op_id = ?",
        (at, attempt.op_id),
    )
