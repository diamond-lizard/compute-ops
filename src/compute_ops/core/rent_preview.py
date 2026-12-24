#!/usr/bin/env python3
# Prepare a rent under the writer: earlier work, exact terms and charge assessment.
"""Nothing here asks anybody anything; the caller holds the writer throughout."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.destroy_resume import resume_interrupted
from compute_ops.core.rent_report import Prior, blockers, prior_lines
from compute_ops.core.rent_stop import refused
from compute_ops.core.rent_terms import agreed_terms
from compute_ops.core.rent_types import RentResult, Status
from compute_ops.core.rent_unseen import look_for_unseen, pending_unseen, unseen_stops
from compute_ops.core.rental_recovery import recover_rentals
from compute_ops.core.rental_selection import begin
from compute_ops.core.rental_selection_key import verified_account
from compute_ops.core.rental_selection_ports import inspect_request
from compute_ops.core.rental_selection_types import SelectionError
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.rent_types import Preflight, RentRequest
    from compute_ops.core.rental_charge_review import Assessment
    from compute_ops.core.rental_selection_types import PreparedRental
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.terms import Quote
    from compute_ops.core.state_access import StateAccess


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


def earlier(owner: WriterLock, access: StateAccess, ports: Preflight) -> Prior:
    """Resume ordinary deletions, then recheck earlier rentals, under the writer."""
    shown = ports.recovery.progress
    deletions = resume_interrupted(owner, access, ports.resolve, ports.sleep, shown)
    return Prior(deletions, recover_rentals(owner, access, ports.recovery))


def prepare(
    owner: WriterLock, access: StateAccess, request: RentRequest, ports: Preflight
) -> Preview | RentResult:
    """Do earlier work, select exact terms and assess charges; never ask anyone.

    Under the new writer, state must be normal and the account the bound one
    before any recovery; a missing key or quote never blocks that cleanup.
    Settling a vanished target moves the local stamp, so the terms are
    rechecked until they agree. A later refusal is blocked with that work.
    Unseen instances are looked for first; any pending or just seen one stops
    the rental after the earlier work.
    """
    begin(access.root)
    verified_account(access.root, ports.selection.check_access, ports.selection.name)
    unseen = look_for_unseen(owner, access, ports.resolve)
    prior = earlier(owner, access, ports)
    stops = unseen_stops(unseen, pending_unseen(owner.root))
    if found := [*blockers(prior), *stops]:
        return RentResult(Status.BLOCKED, "\n".join([*found, *prior_lines(prior)]))
    try:
        prepared, assessed = agreed_terms(owner, access, request, ports)
    except (SelectionError, StateError) as error:
        return refused(error, prior)
    return Preview(prepared, assessed.scope.quote, assessed, prior)
