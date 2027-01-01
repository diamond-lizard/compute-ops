#!/usr/bin/env python3
# Recheck consented terms under a fresh writer, before anything can be spent.
"""Any difference since the preview refuses for a fresh one; nothing is sent."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.blacklist_refusal import require_unlisted_now
from compute_ops.core.contradiction_text import pending_refusals
from compute_ops.core.rent_price_refusal import require_rates
from compute_ops.core.rent_refusals import listing_refusal, review, stale
from compute_ops.core.rent_returned import check_returned
from compute_ops.core.rent_terms import charge_request
from compute_ops.core.rent_types import RentResult, Status
from compute_ops.core.rent_unseen_stops import pending_unseen, unseen_stops
from compute_ops.core.rental_charge_review import assess
from compute_ops.core.rental_selection import select_rental
from compute_ops.core.rental_selection_types import Refusal, SelectionError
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


def admit(  # noqa: PLR0913
    owner: WriterLock,
    access: StateAccess,
    request: RentRequest,
    ports: Preflight,
    seen: Preview,
    *,
    acknowledged: ExposureScope | None,
) -> Admitted | RentResult:
    """Recheck terms, account, key, volume, blacklist, listing and charges.

    The caller holds the writer. Nothing is resumed, recovered or spent. The
    local stamp, the exact accepted terms and the full assessment must equal what
    was shown; a vanished target, a settled absence, a new exposure, a moved
    rate, or a returned instance or one without a record which was not shown, in
    a fresh listing, all refuse. Never-shown instances and contradicting records
    refuse before all of that.
    """
    owner.require_root(access.root)
    stops = unseen_stops((), pending_unseen(owner.root), access.tool)
    stops += pending_refusals(owner.root, access.tool.command_name)
    if stops:
        return RentResult(Status.BLOCKED, "\n".join(stops))
    require_rates(access.root, access.tool.command_name)
    original = seen.prepared
    if local_evidence(owner.root).observed != original.observed:
        # An addition to the blacklist moves the stamp too: name it, not the stamp.
        require_unlisted_now(owner.root, original.offer, access.tool.command_name)
        return stale("local state changed since the preview")
    try:
        locked = select_rental(
            access, ports.selection, request.selection, accepted=original
        )
    except SelectionError as error:
        if error.reason not in CHANGES:
            raise
        return stale(str(error))
    returned = check_returned(access, ports.listing, locked.proof)
    if refusal := listing_refusal(returned, seen):
        return refusal
    found = assess(owner, charge_request(access, ports, locked))
    reviewed = review(found, seen, acknowledged)
    if isinstance(reviewed, RentResult):
        return reviewed
    return Admitted(original, locked, reviewed)
