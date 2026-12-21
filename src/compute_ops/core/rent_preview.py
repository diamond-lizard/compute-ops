#!/usr/bin/env python3
# Prepare a rent under the writer: earlier work, exact terms and charge assessment.
"""Nothing here asks anybody anything; the caller holds the writer throughout."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from compute_ops.core.destroy_resume import resume_interrupted
from compute_ops.core.rent_delivery_stages import first_quote
from compute_ops.core.rent_report import Prior, blockers, prior_lines
from compute_ops.core.rent_stop import refused
from compute_ops.core.rent_types import RentResult, Status
from compute_ops.core.rental_charge_review import Request, assess
from compute_ops.core.rental_recovery import recover_rentals
from compute_ops.core.rental_selection import begin, select_rental
from compute_ops.core.rental_selection_key import verified_account
from compute_ops.core.rental_selection_ports import inspect_request
from compute_ops.core.rental_selection_types import Refusal, SelectionError, refuse
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.rent_types import Preflight, RentRequest
    from compute_ops.core.rental_charge_review import Assessment
    from compute_ops.core.rental_selection_types import PreparedRental
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.terms import Quote
    from compute_ops.core.state_access import StateAccess

SETTLES: Final = 3
MOVING: Final = "local state kept changing during preparation; run again"


@dataclass(frozen=True, slots=True)
class Preview:
    """The terms shown, the exact first quote and the assessment answered."""

    prepared: PreparedRental
    first: Quote
    assessment: Assessment
    prior: Prior


def validate(access: StateAccess, ports: Preflight, request: RentRequest) -> None:
    """Refuse an impossible request or a pending restoration; local and pure."""
    inspect_request(ports.selection, request.selection, None, None)
    begin(access.root)


def charge_request(
    access: StateAccess, ports: Preflight, prepared: PreparedRental
) -> Request:
    """Describe the rental about to be admitted for a charge assessment."""
    quote = first_quote(prepared)
    return Request(access, ports.resolve, prepared.policy, quote, ports.prices)


def earlier(owner: WriterLock, access: StateAccess, ports: Preflight) -> Prior:
    """Resume ordinary deletions, then recheck earlier rentals, under the writer."""
    deletions = resume_interrupted(owner, access, ports.resolve, ports.sleep)
    return Prior(deletions, recover_rentals(owner, access, ports.recovery))


def _agreed(
    owner: WriterLock, access: StateAccess, request: RentRequest, ports: Preflight
) -> tuple[PreparedRental, Assessment]:
    """Select and assess until both agree on the local stamp and the account."""
    named = request.selection
    prepared = select_rental(access, ports.selection, named)
    for _ in range(SETTLES):
        assessed = assess(owner, charge_request(access, ports, prepared))
        scope, proof = assessed.scope, prepared.proof
        if (scope.provider, scope.account_id) != (proof.provider, proof.account_id):
            refuse(Refusal.ACCOUNT, "the account changed during preparation")
        if scope.observed == prepared.observed:
            return prepared, assessed
        prepared = select_rental(access, ports.selection, named, accepted=prepared)
    raise SelectionError(Refusal.STATE, MOVING)


def prepare(
    owner: WriterLock, access: StateAccess, request: RentRequest, ports: Preflight
) -> Preview | RentResult:
    """Do earlier work, select exact terms and assess charges; never ask anyone.

    Under the new writer, state must be normal and the account the bound one
    before any recovery; a missing key or quote never blocks that cleanup.
    Settling a vanished target moves the local stamp, so the terms are
    rechecked until they agree. A later refusal is blocked with that work.
    """
    begin(access.root)
    verified_account(access.root, ports.selection.check_access, ports.selection.name)
    prior = earlier(owner, access, ports)
    if found := blockers(prior):
        return RentResult(Status.BLOCKED, "\n".join([*found, *prior_lines(prior)]))
    try:
        prepared, assessed = _agreed(owner, access, request, ports)
    except (SelectionError, StateError) as error:
        return refused(error, prior)
    return Preview(prepared, assessed.scope.quote, assessed, prior)
