#!/usr/bin/env python3
# Rent one named instance: prepare, ask three separate questions, deliver, settle.
"""One internal entry; the writer is never held while anybody is asked."""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core.confirmation import ConfirmationRequiredError, confirmed
from compute_ops.core.rent_admission import admit
from compute_ops.core.rent_delivery import deliver
from compute_ops.core.rent_delivery_types import Status as Delivered
from compute_ops.core.rent_preview import prepare, validate
from compute_ops.core.rent_report import failure_text, preview_text
from compute_ops.core.rent_types import RentResult, Status
from compute_ops.core.rental_charge_choice import acknowledge
from compute_ops.core.retry_quit import Request as RetryRequest
from compute_ops.core.retry_quit import retry_or_quit
from compute_ops.core.retry_quit_choice import unresolved
from compute_ops.core.state.locks import writer
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.confirmation import Confirmation
    from compute_ops.core.rent_delivery_types import Delivery
    from compute_ops.core.rent_types import Askers, RentPorts, RentRequest
    from compute_ops.core.state_access import StateAccess

type Arguments = tuple[StateAccess, RentRequest, RentPorts, Askers]


def _settle(args: Arguments, delivery: Delivery) -> RentResult:
    access, request, ports, askers = args
    if delivery.status is Delivered.READY:
        return RentResult(Status.RENTED, "The rental is ready.", delivery)
    text = failure_text(delivery)
    ticket = None if delivery.cleanup is None else delivery.cleanup.ticket
    if ticket is None:
        return RentResult(Status.FOLLOW_UP, text, delivery)
    ask, why = RetryRequest(ticket, request.waiting, askers.retry, access.tool), ""
    try:
        outcome = retry_or_quit(access.root, ports.sessions, ask)
    except StateError as error:
        outcome, why = unresolved(ticket, access.tool.command_name), f"\n{error}"
    return RentResult(
        Status.FOLLOW_UP, f"{text}{why}\n{outcome.report}", delivery, outcome
    )


def _once(args: Arguments, consent: Confirmation) -> RentResult:
    access, request, ports, askers = args
    pre = ports.preflight
    validate(access, pre, request)
    with writer(access.root) as owner:
        seen = prepare(owner, access, request, pre)
    if isinstance(seen, RentResult):
        return seen
    scope = acknowledge(askers.charges, seen.assessment, access.tool.command_name)
    if seen.assessment.items and scope is None:
        return RentResult(Status.CHARGES, "Outstanding charges were not acknowledged")
    ref, text = seen.prepared.request.instance, preview_text(seen.prepared, seen.prior)
    if not confirmed(f"rent instance {ref.provider}:{ref.native_id}", text, consent):
        return RentResult(Status.DECLINED, "The rental was not confirmed")
    with writer(access.root) as owner:
        admitted = admit(owner, access, request, pre, seen, acknowledged=scope)
        if isinstance(admitted, RentResult):
            return admitted
        plan, review = admitted.locked, admitted.review
        done = deliver(owner, access, plan, pre.selection, ports.delivery, review)
    return _settle(args, done)


def _round(
    args: Arguments, consent: Confirmation, past: list[RentResult]
) -> RentResult:
    try:
        return _once(args, consent)
    except ConfirmationRequiredError as error:
        if not past:
            raise
        return RentResult(Status.FOLLOW_UP, str(error), past[-1].delivery)


def rent(
    access: StateAccess, request: RentRequest, ports: RentPorts, askers: Askers
) -> RentResult:
    """Rent the named instance; a retry asks every question afresh."""
    args, consent = (access, request, ports, askers), askers.consent
    past: list[RentResult] = []
    for _ in range(request.retries + 1):
        result = _round(args, consent, past)
        if result.outcome is None or not result.outcome.fresh_preview_required:
            return replace(result, earlier=tuple(past))
        past.append(result)
        consent = replace(consent, given_in_advance=False)
    text = f"{past[-1].detail}\nThe retry bound was reached; run it again deliberately."
    return replace(
        past[-1], status=Status.RETRY_LIMIT, detail=text, earlier=tuple(past[:-1])
    )
