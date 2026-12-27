#!/usr/bin/env python3
# Settle an unready rent and report a stop together with what earlier work did.
"""Reports come from typed evidence only; nothing here sends, releases or spends."""

from dataclasses import replace
from typing import TYPE_CHECKING, Final

from compute_ops.core.rent_delivery_reasons import reason
from compute_ops.core.rent_delivery_types import Status as Delivered
from compute_ops.core.rent_readable import read_failure, volume_line
from compute_ops.core.rent_report import failure_text, prior_lines
from compute_ops.core.rent_types import RentResult, Status
from compute_ops.core.retry_quit import Request as RetryRequest
from compute_ops.core.retry_quit import retry_or_quit
from compute_ops.core.retry_quit_choice import Disposition, Outcome, unresolved
from compute_ops.core.settlement_refusals import (
    CandidateStandsError,
    LiveMatchError,
    UnverifiedAbsenceError,
)
from compute_ops.core.state.damaged_record import DamagedRecordError
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.rent_delivery_types import Delivery
    from compute_ops.core.rent_report import Prior
    from compute_ops.core.rent_types import Askers, RentPorts, RentRequest
    from compute_ops.core.retry_quit_state import Ticket
    from compute_ops.core.state_access import StateAccess

type Arguments = tuple[StateAccess, RentRequest, RentPorts, Askers]

DAMAGED: Final = "compute-ops cannot release it because its record is damaged."
UNSETTLED: Final = (
    StateError,
    CandidateStandsError,
    LiveMatchError,
    UnverifiedAbsenceError,
)


def with_prior(status: Status, text: str, prior: Prior) -> RentResult:
    """End without a delivery, adding what earlier work did under the writer."""
    return RentResult(status, "\n".join([text, *prior_lines(prior)]))


def refused(error: Exception, prior: Prior) -> RentResult:
    """Report a refusal as blocked once earlier work happened; else raise it as is."""
    if not prior_lines(prior):
        raise error
    return with_prior(Status.BLOCKED, str(error), prior)


def _unreleasable(ticket: Ticket, why: str = DAMAGED) -> Outcome:
    """Leave the attempt untouched and name the console, not a release command."""
    report = (
        f"Rental attempt {ticket.attempt_id} (label {ticket.label}) stays "
        f"unresolved and may still bill. {why} Check the Vast console for its label."
    )
    return Outcome(Disposition.UNRESOLVED, ticket.attempt_id, ticket.label, report)


def settle(args: Arguments, delivery: Delivery) -> RentResult:
    """Ask retry-or-quit for an unready delivery; an unproven negative frees nothing."""
    access, request, ports, askers = args
    if delivery.status is Delivered.READY:
        return RentResult(Status.RENTED, "The rental is ready.", delivery)
    text = "\n".join([failure_text(delivery), *delivery.terms_lines()])
    ticket = None if delivery.cleanup is None else delivery.cleanup.ticket
    if ticket is None:
        held = delivery.unresolved
        if delivery.status is Delivered.UNRESOLVED_VOLUME and held is not None:
            text = f"{text}\n{volume_line(access, held.attempt_id)}"
        return RentResult(Status.FOLLOW_UP, text, delivery)
    ask, why = RetryRequest(ticket, request.waiting, askers.retry, access.tool), ""
    try:
        # Read first: no question is asked which could not be carried out.
        if (failed := read_failure(access.root, ticket.attempt_id)) is None:
            outcome = retry_or_quit(access.root, ports.sessions, ask)
        else:
            outcome = _unreleasable(ticket, failed.why)
            why = f"\n{failed.error}"
    except DamagedRecordError as error:
        outcome, why = _unreleasable(ticket), f"\n{error}"
    except UNSETTLED as error:
        outcome, why = unresolved(ticket, access.tool.command_name), f"\n{error}"
    except Exception as error:  # noqa: BLE001 - the delivery report must survive
        name, attempt = access.tool.command_name, ticket.attempt_id
        report = (
            f"Rental attempt {attempt} (label {ticket.label}) may still bill. Its "
            f"release may already be saved: check `{name} status`. If it is still "
            f"unresolved, run `{name} forget --rental-attempt {attempt}`."
        )
        outcome = replace(unresolved(ticket, name), report=report)
        why = f"\n{reason(error)}"
    return RentResult(
        Status.FOLLOW_UP, f"{text}{why}\n{outcome.report}", delivery, outcome
    )
