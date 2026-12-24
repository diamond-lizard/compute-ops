#!/usr/bin/env python3
# Recheck consented terms under a fresh writer, before anything can be spent.
"""Any difference since the preview refuses for a fresh one; nothing is sent."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.rent_terms import charge_request
from compute_ops.core.rent_types import RentResult, Status
from compute_ops.core.rent_unseen import pending_unseen, unseen_stops
from compute_ops.core.rental_charge_choice import UnacknowledgedError, confirm
from compute_ops.core.rental_charge_review import assess
from compute_ops.core.rental_selection import select_rental
from compute_ops.core.rental_selection_types import Refusal, SelectionError
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from compute_ops.core.rent_preview import Preview
    from compute_ops.core.rent_types import Preflight, RentRequest
    from compute_ops.core.rental_selection_types import PreparedRental
    from compute_ops.core.state.exposure import ExposureReview, ExposureScope
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state_access import StateAccess

CHANGES = (Refusal.CHANGED, Refusal.STATE)


@dataclass(frozen=True, slots=True)
class Admitted:
    """The original terms, their locked recheck and the review to spend on."""

    original: PreparedRental
    locked: PreparedRental
    review: ExposureReview | None


def _stale(why: str) -> RentResult:
    text = f"{why}; nothing was sent. Run it again for a fresh preview."
    return RentResult(Status.STALE, text)


def admit(  # noqa: PLR0913
    owner: WriterLock,
    access: StateAccess,
    request: RentRequest,
    ports: Preflight,
    seen: Preview,
    *,
    acknowledged: ExposureScope | None,
) -> Admitted | RentResult:
    """Recheck terms, account, key, volume and charges under the borrowed writer.

    Nothing is resumed, recovered or spent. The local stamp, the exact accepted
    terms and the full assessment must equal what was shown; a vanished target,
    a settled absence, a new exposure or a moved rate all refuse.
    """
    owner.require_root(access.root)
    if stops := unseen_stops((), pending_unseen(owner.root)):
        return RentResult(Status.BLOCKED, "\n".join(stops))
    original = seen.prepared
    if local_evidence(owner.root).observed != original.observed:
        return _stale("local state changed since the preview")
    try:
        locked = select_rental(
            access, ports.selection, request.selection, accepted=original
        )
    except SelectionError as error:
        if error.reason not in CHANGES:
            raise
        return _stale(str(error))
    found = assess(owner, charge_request(access, ports, locked))
    try:
        review = confirm(found, seen.assessment.scope, acknowledged)
    except UnacknowledgedError as error:
        return RentResult(Status.CHARGES, str(error))
    except StateError as error:
        return _stale(str(error))
    return Admitted(original, locked, review)
