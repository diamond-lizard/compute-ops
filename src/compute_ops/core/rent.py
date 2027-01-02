#!/usr/bin/env python3
# Rent one named instance: prepare, ask three separate questions, deliver, settle.
"""One internal entry; the writer is never held while anybody is asked."""

from dataclasses import replace
from typing import TYPE_CHECKING, Final

from compute_ops.core.confirmation import ConfirmationRequiredError, confirmed
from compute_ops.core.rent_delivery_reasons import reason
from compute_ops.core.rent_locked import locked
from compute_ops.core.rent_preview import prepare, validate
from compute_ops.core.rent_preview_text import preview_text, unasked
from compute_ops.core.rent_stop import refused, settle, with_prior
from compute_ops.core.rent_types import RentResult, Status
from compute_ops.core.rental_charge_choice import MISSING, acknowledge
from compute_ops.core.rental_selection_types import SelectionError
from compute_ops.core.state.locks import writer
from compute_ops.core.stopped_work import done_before, noting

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
    with noting(lambda: done_before(seen.prior)):  # nothing has shown it yet
        try:
            pre.programs()  # after earlier rentals are dealt with, before any question
        except SelectionError as error:
            return refused(error, seen.prior)
        command = access.tool.command_name
        scope = acknowledge(askers.charges, seen.assessment, command)
        if seen.assessment.items and scope is None:
            return with_prior(Status.CHARGES, MISSING, seen.prior)
    ref = seen.prepared.request.instance
    text = preview_text(seen.prepared, seen.prior, *seen.notes)
    try:
        said = confirmed(f"rent offer {ref.provider}:{ref.native_id}", text, consent)
    except (ConfirmationRequiredError, EOFError, OSError, ValueError) as error:
        return refused(unasked(error), seen.prior)  # consent is never assumed
    if not said:
        return with_prior(Status.DECLINED, "The rental was not confirmed", seen.prior)
    done = locked(args, seen, scope)
    return done if isinstance(done, RentResult) else settle(args, done)


def _round(
    args: Arguments, consent: Confirmation, past: list[RentResult]
) -> RentResult:
    try:
        found = _once(args, consent)
    except Exception as error:
        if not past:
            raise
        why = (
            str(error)
            if isinstance(error, ConfirmationRequiredError)
            else reason(error)
        )
        why = "\n".join([why, *getattr(error, "__notes__", ())])
        found = RentResult(Status.FOLLOW_UP, f"{why}\n{STOPPED}")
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
