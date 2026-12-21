"""Renting the one specific offer the operator named.

There is no default offer and no fallback. The offer named is looked up, checked
for the two things that would waste the rental outright, shown with its price
and the planned volume attachment, then accepted exactly as named.
It is never re-searched, and never quietly swapped for a cheaper or a larger
one, so which machine and which price were agreed to is never in doubt.

The same volume plan drives the preview and the attachment, so confirmation
cannot promise one thing while the rental does another. Nothing is recorded, verified
or sent until the operator has agreed.
"""

from typing import TYPE_CHECKING

from compute_ops.core.confirmation import Confirmation, confirmed
from compute_ops.core.volume_action import require_canonical_mount, require_means
from compute_ops.core.volume_plan import creates_volume
from compute_ops.providers.vast.offer_lookup import look_up_offer
from compute_ops.providers.vast.offer_validation import check_offer
from compute_ops.providers.vast.rent_live import check_live_offer
from compute_ops.providers.vast.rent_stages import carry_out
from compute_ops.providers.vast.rent_summary import summarise_rental
from compute_ops.providers.vast.rent_terms import MISSING, RentalTermsError, check_terms
from compute_ops.providers.vast.volume_provisioning import capacity_offer

if TYPE_CHECKING:
    from compute_ops.core.state.resources import Resource
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.vast.rent_request import RentalRequest
    from compute_ops.providers.vast.vast_client import VastClient


class RentalDeclinedError(Exception):
    """Raised when the operator was shown the offer and chose not to rent it."""

    def __init__(self, offer_id: int) -> None:
        """Record which offer was declined."""
        self.offer_id = offer_id
        super().__init__(f"offer {offer_id} was not confirmed; nothing was rented")


def rent_named_offer(
    client: VastClient,
    access: StateAccess,
    request: RentalRequest,
    confirmation: Confirmation,
) -> Resource:
    """Rent exactly the offer named, once the operator has confirmed it."""
    require_canonical_mount(request.volume_plan, request.mount_path)
    offer = look_up_offer(client, request.offer_id, request.requirement.disk_gb)
    check_offer(offer, request.requirement)
    terms = request.terms
    if terms is None:
        raise RentalTermsError(MISSING)
    require_means(request.volume_plan, request.mount_path, terms.volume)
    accepted = check_terms(terms, offer, request.requirement)
    check_live_offer(offer, accepted)
    if terms.volume is not None and creates_volume(request.volume_plan.intent):
        capacity_offer(client, offer.machine_id, terms.volume)
    agreed = confirmed(
        f"rent offer {offer.offer_id} at ${accepted.hourly_rate:f}/hour",
        summarise_rental(offer, request.volume_plan, terms),
        confirmation,
    )
    if not agreed:
        raise RentalDeclinedError(request.offer_id)
    return carry_out(client, access, request, terms, offer)
