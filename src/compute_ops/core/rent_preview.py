#!/usr/bin/env python3
# Prepare a rent under the writer: earlier work, exact terms and charge assessment.
"""Nothing here asks anybody anything; the caller holds the writer throughout."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.contradiction_text import pending_refusals
from compute_ops.core.destroy_resume import resume_interrupted
from compute_ops.core.release_advice import release_advice
from compute_ops.core.rent_report import Prior, blockers
from compute_ops.core.rent_returned import check_returned
from compute_ops.core.rent_stop import refused, with_prior
from compute_ops.core.rent_terms import agreed_terms
from compute_ops.core.rent_types import RentResult, Status
from compute_ops.core.rent_unseen import look_for_unseen
from compute_ops.core.rent_unseen_stops import pending_unseen, seen_since, unseen_stops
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
    from compute_ops.providers.base.identity import ResourceId


@dataclass(frozen=True, slots=True)
class Preview:
    """The terms shown, the exact first quote and the assessment answered.

    ``notes`` are warnings to show before consent, which block nothing;
    ``shown`` names the instances without a record which they list.
    """

    prepared: PreparedRental
    first: Quote
    assessment: Assessment
    prior: Prior
    notes: tuple[str, ...] = ()
    shown: frozenset[ResourceId] = frozenset()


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
    Unseen instances are looked for first, and an acknowledged delete whose
    instance is unlisted is settled, before the earlier work can delete its
    volume. After that work, a failure to remove a settled one's pin stops the
    rental, as do instances still pending or just seen, any listed instance
    which state recorded as gone or let go of, and a listing which cannot show
    that; these and contradicting records are named beside any other blocker.
    """
    begin(access.root)
    check, name = ports.selection.check_access, ports.selection.name
    proof = verified_account(access.root, check, name)
    shown = ports.recovery.progress
    looked = look_for_unseen(owner, access, ports.resolve, shown)
    prior = earlier(owner, access, ports)
    failed = [] if looked.failed is None else [str(looked.failed)]
    seen = seen_since(owner.root, looked.before)
    stops = unseen_stops(seen, pending_unseen(owner.root), access.tool)
    stops += pending_refusals(owner.root, access.tool.command_name)
    found = [*failed, *blockers(prior), *release_advice(access, prior), *stops]
    try:
        returned = check_returned(access, ports.listing, proof)
        if found := [*found, *returned.stops]:
            return with_prior(Status.BLOCKED, "\n".join(found), prior)
        prepared, assessed = agreed_terms(owner, access, request, ports)
    except (SelectionError, StateError) as error:
        return refused(error, prior)
    quote = assessed.scope.quote
    return Preview(prepared, quote, assessed, prior, returned.notes, returned.shown)
