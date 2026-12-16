#!/usr/bin/env python3
# Persist accepted evidence before returning to the dispatching service.
"""Prepare exactly one creation attempt inside a short local transaction."""

from typing import TYPE_CHECKING

from vast_engine.state.admission import require_admission
from vast_engine.state.attempts import Attempt, authorize, read_attempt
from vast_engine.state.operations_store import open_rental
from vast_engine.state.recovery import require_normal
from vast_engine.state.schema import StateError
from vast_engine.state.term_rows import store_terms
from vast_engine.state.values import checked_integer

if TYPE_CHECKING:
    from vast_engine.state.bindings import VerifiedAccount
    from vast_engine.state.creation_request import CreateRequest
    from vast_engine.state.operation_ids import OperationIds
    from vast_engine.state.rental import Rental


def record_dispatch(
    slot: OperationIds,
    proof: VerifiedAccount,
    request: CreateRequest,
    at: int,
) -> Attempt:
    """Write the exact terms for the current creation stage before any send."""
    db, op_id = slot.db, slot.op_id
    require_normal(db)
    quote = request.quote
    volume, fresh = request.authorized_attachment(db, proof, op_id)
    attempt_id = slot.next_id()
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
    slot: OperationIds,
    proof: VerifiedAccount,
    policy: Rental,
    request: CreateRequest,
    at: int,
) -> Attempt:
    """Start with the requested fresh storage or the instance, never both."""
    db = slot.db
    authorize(db, proof, proof.provider)
    require_normal(db)
    require_admission(db, proof, policy, request)
    open_rental(slot, proof.provider, policy, at)
    return record_dispatch(slot, proof, request, at)
