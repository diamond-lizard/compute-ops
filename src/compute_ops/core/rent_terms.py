#!/usr/bin/env python3
# Imported by rent preparation and admission: the terms and the charge request.
"""Selection and charge assessment must agree on the same state and account."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.rent_delivery_stages import first_quote
from compute_ops.core.rental_charge_review import Request, assess
from compute_ops.core.rental_selection import select_rental
from compute_ops.core.rental_selection_types import Refusal, SelectionError, refuse

if TYPE_CHECKING:
    from compute_ops.core.rent_types import Preflight, RentRequest
    from compute_ops.core.rental_charge_review import Assessment
    from compute_ops.core.rental_selection_types import PreparedRental
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state_access import StateAccess

SETTLES: Final = 3
MOVING: Final = "local state kept changing during preparation; run again"


def charge_request(
    access: StateAccess, ports: Preflight, prepared: PreparedRental
) -> Request:
    """Describe the rental about to be admitted for a charge assessment."""
    quote = first_quote(prepared)
    return Request(access, ports.resolve, prepared.policy, quote, ports.prices)


def agreed_terms(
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
