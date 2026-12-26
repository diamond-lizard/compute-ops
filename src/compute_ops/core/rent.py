#!/usr/bin/env python3
# Rent one named instance: prepare, ask three separate questions, deliver, settle.
"""One internal entry; the writer is never held while anybody is asked."""

from dataclasses import replace
from typing import TYPE_CHECKING, Final

from compute_ops.core.confirmation import ConfirmationRequiredError, confirmed
from compute_ops.core.rent_admission import admit
from compute_ops.core.rent_delivery import deliver
from compute_ops.core.rent_preview import prepare, validate
from compute_ops.core.rent_preview_text import preview_text
from compute_ops.core.rent_stop import STOPS, refused, settle, with_prior
from compute_ops.core.rent_types import RentResult, Status
from compute_ops.core.rental_charge_choice import MISSING, acknowledge
from compute_ops.core.state.locks import writer

if TYPE_CHECKING:
    from compute_ops.core.confirmation import Confirmation
    from compute_ops.core.rent_stop import Arguments
    from compute_ops.core.rent_types import Askers, RentPorts, RentRequest
    from compute_ops.core.state_access import StateAccess

STOPPED: Final = (
    "The fresh retry stopped; the earlier round's result is kept. "
    "Check local state before running it again."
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
        return with_prior(Status.CHARGES, MISSING, seen.prior)
    ref = seen.prepared.request.instance
    text = preview_text(seen.prepared, seen.prior, *seen.notes)
    try:
        said = confirmed(f"rent instance {ref.provider}:{ref.native_id}", text, consent)
    except ConfirmationRequiredError as error:
        return refused(error, seen.prior)
    if not said:
        return with_prior(Status.DECLINED, "The rental was not confirmed", seen.prior)
    with writer(access.root) as owner:
        admitted = admit(owner, access, request, pre, seen, acknowledged=scope)
        if isinstance(admitted, RentResult):
            return admitted
        plan, review = admitted.locked, admitted.review
        done = deliver(owner, access, plan, pre.selection, ports.delivery, review)
    return settle(args, done)


def _round(
    args: Arguments, consent: Confirmation, past: list[RentResult]
) -> RentResult:
    try:
        found = _once(args, consent)
    except STOPS as error:
        if not past:
            raise
        found = RentResult(Status.FOLLOW_UP, f"{error}\n{STOPPED}")
    keep = past[-1].delivery if past else None
    return replace(found, delivery=found.delivery or keep)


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
