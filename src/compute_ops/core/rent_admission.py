#!/usr/bin/env python3
# Recheck consented terms under a fresh writer, before anything can be spent.
"""Any difference since the preview refuses for a fresh one; nothing is sent."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.rent_preview import charge_request
from compute_ops.core.rent_types import RentResult, Status
from compute_ops.core.rental_charge_review import assess
from compute_ops.core.rental_selection import select_rental
from compute_ops.core.rental_selection_types import Refusal, SelectionError
from compute_ops.core.state.exposure import ExposureReview
from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from compute_ops.core.rent_preview import Preview
    from compute_ops.core.rent_types import Preflight, RentRequest
    from compute_ops.core.rental_selection_types import PreparedRental
    from compute_ops.core.state.exposure import ExposureScope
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
    if found.scope != seen.assessment.scope:
        return _stale("outstanding charges or local state changed")
    if not found.items:
        return Admitted(original, locked, None)
    if acknowledged != found.scope:
        return RentResult(Status.CHARGES, "Outstanding charges were not acknowledged")
    review = ExposureReview(found.scope, found.scope, found.others)
    return Admitted(original, locked, review)
