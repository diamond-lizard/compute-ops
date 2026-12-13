#!/usr/bin/env python3
# Persist accepted evidence before returning to the dispatching service.
"""Prepare exactly one creation attempt inside a short local transaction."""

import sqlite3

from vast_engine.identity import ResourceKind
from vast_engine.state.attempts import Attempt, authorize, read_attempt, unresolved
from vast_engine.state.bindings import VerifiedAccount
from vast_engine.state.operations_store import allocate_id, open_rental
from vast_engine.state.rental import Rental
from vast_engine.state.schema import StateError
from vast_engine.state.term_rows import store_terms
from vast_engine.state.terms import Quote
from vast_engine.state.values import checked_integer


def _attachment(
    db: sqlite3.Connection,
    op_id: str,
    kind: ResourceKind,
) -> tuple[str | None, str | None]:
    """Resolve only the rental's own attachment, never an unrelated volume."""
    mode, existing = db.execute(
        "SELECT attachment, existing_volume_id FROM rental WHERE op_id = ?",
        (op_id,),
    ).fetchone()
    if kind is ResourceKind.VOLUME:
        if mode != "fresh":
            message = "No fresh volume requested"
            raise StateError(message)
        return None, None
    if mode != "fresh":
        return existing, None
    volume = db.execute(
        "SELECT result_id, attempt_id FROM attempt WHERE op_id = ? "
        "AND kind = 'volume' AND status = 'confirmed'",
        (op_id,),
    ).fetchone()
    if volume is None:
        message = "Confirm the fresh volume before creating an instance"
        raise StateError(message)
    return volume[0], volume[1]


def record_dispatch(
    db: sqlite3.Connection,
    op_id: str,
    prefix: str,
    quote: Quote,
    at: int,
) -> Attempt:
    """Write the exact terms for the current creation stage before any send."""
    volume, fresh = _attachment(db, op_id, quote.kind)
    attempt_id = allocate_id(db)
    inserted = db.execute(
        "INSERT INTO attempt (attempt_id, op_id, provider, label, status, kind, "
        "created_at, changed_at, handle, currency) "
        "SELECT ?, op_id, provider, ?, 'unconfirmed', ?, ?, ?, ?, ? FROM operation "
        "WHERE op_id = ? AND stage = ? AND disposition = 'open'",
        (
            attempt_id,
            f"{prefix}_{attempt_id}",
            quote.kind.value,
            checked_integer(at),
            at,
            quote.handle,
            quote.currency,
            op_id,
            f"{quote.kind.value}_create",
        ),
    )
    if inserted.rowcount != 1:
        message = "Creation stage does not permit this dispatch"
        raise StateError(message)
    store_terms(db, attempt_id, quote.terms, volume, fresh)
    return read_attempt(db, attempt_id)


def start_rental(
    db: sqlite3.Connection,
    proof: VerifiedAccount,
    policy: Rental,
    quote: Quote,
    at: int,
) -> Attempt:
    """Start with the requested fresh storage or the instance, never both."""
    authorize(db, proof, proof.provider)
    pending = db.execute(
        "SELECT 1 FROM operation WHERE purpose = 'rental' "
        "AND disposition IN ('open', 'unresolved') LIMIT 1",
    ).fetchone()
    if pending or unresolved(db):
        message = "Recover the outstanding rental before spending again"
        raise StateError(message)
    op_id = open_rental(db, proof.provider, policy, at)
    return record_dispatch(db, op_id, policy.prefix, quote, at)
