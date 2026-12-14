#!/usr/bin/env python3
# Persist accepted evidence before returning to the dispatching service.
"""Prepare exactly one creation attempt inside a short local transaction."""

import sqlite3

from vast_engine.state.attempts import Attempt, authorize, read_attempt, unresolved
from vast_engine.state.bindings import VerifiedAccount
from vast_engine.state.creation_request import CreateRequest
from vast_engine.state.operations_store import allocate_id, open_rental
from vast_engine.state.recovery import require_normal
from vast_engine.state.rental import Rental
from vast_engine.state.schema import StateError
from vast_engine.state.term_rows import store_terms
from vast_engine.state.values import checked_integer


def record_dispatch(
    db: sqlite3.Connection,
    proof: VerifiedAccount,
    op_id: str,
    request: CreateRequest,
    at: int,
) -> Attempt:
    """Write the exact terms for the current creation stage before any send."""
    require_normal(db)
    quote = request.quote
    volume, fresh = request.authorized_attachment(db, proof, op_id)
    attempt_id = allocate_id(db)
    inserted = db.execute(
        "INSERT INTO attempt (attempt_id, op_id, provider, label, status, kind, "
        "created_at, changed_at, handle, currency) "
        "SELECT ?1, op_id, provider, label_prefix || '_' || ?1, 'unconfirmed', "
        "?, ?, ?, ?, ? FROM operation JOIN rental USING (op_id) "
        "WHERE op_id = ? AND stage = ? AND disposition = 'open'",
        (
            attempt_id,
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
    request: CreateRequest,
    at: int,
) -> Attempt:
    """Start with the requested fresh storage or the instance, never both."""
    authorize(db, proof, proof.provider)
    require_normal(db)
    pending = db.execute(
        "SELECT 1 FROM operation WHERE purpose = 'rental' "
        "AND disposition IN ('open', 'unresolved') LIMIT 1",
    ).fetchone()
    if pending or unresolved(db):
        message = "Recover the outstanding rental before spending again"
        raise StateError(message)
    op_id = open_rental(db, proof.provider, policy, at)
    return record_dispatch(db, proof, op_id, request, at)
