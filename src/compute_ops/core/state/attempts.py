#!/usr/bin/env python3
# Inspect durable attempts or retain uncertainty after a possible dispatch.
"""A lookup without a reliable match never proves a refusal."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.core.state.bindings import verify_account
from compute_ops.core.state.candidates import claimed_elsewhere, keep_candidate
from compute_ops.core.state.recovery import require_normal
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.term_reads import read_terms
from compute_ops.core.state.terms import Quote
from compute_ops.core.state.values import checked_integer
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.providers.base.verified_account import VerifiedAccount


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
    candidate_claimed: bool = False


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
    quote = Quote(row[4], row[5], read_terms(db, attempt_id, ResourceKind(row[6])))
    status = AttemptStatus(row[3])
    held = (row[7], row[8], claimed_elsewhere(db, attempt_id, row[1], quote, row[7]))
    return Attempt(attempt_id, row[0], row[1], row[2], status, quote, *held)


def authorize(db: sqlite3.Connection, proof: VerifiedAccount, provider: str) -> None:
    """Require a caller-owned transaction and the attempt's verified account."""
    if not db.in_transaction or provider != proof.provider:
        message = "Expected a transaction for the verified provider"
        raise StateError(message)
    verify_account(db, proof)


def mark_unclear(
    db: sqlite3.Connection,
    proof: VerifiedAccount,
    attempt_id: str,
    at: int,
    candidate_id: str | None = None,
) -> None:
    """Retain the possible charge after an ambiguous reply; never retry it."""
    require_normal(db)
    attempt = read_attempt(db, attempt_id)
    authorize(db, proof, attempt.provider)
    if attempt.status not in (AttemptStatus.UNCONFIRMED, AttemptStatus.UNCLEAR):
        message = "Cannot reopen a settled attempt"
        raise StateError(message)
    keep_candidate(db, attempt_id, candidate_id)
    if attempt.status is AttemptStatus.UNCLEAR:
        return
    db.execute(
        "UPDATE attempt SET status = 'unclear', changed_at = ? WHERE attempt_id = ?",
        (checked_integer(at), attempt_id),
    )
    db.execute(
        "UPDATE operation SET stage = 'lookup', disposition = 'unresolved', "
        "changed_at = ? WHERE op_id = ?",
        (at, attempt.op_id),
    )
