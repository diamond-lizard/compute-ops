"""Renting the one specific offer the operator named.

There is no default offer and no fallback. The offer named is looked up, checked
for the two things that would waste the rental outright, shown with its price
and what it means for the workflow's cache, and then accepted exactly as named.
It is never re-searched, and never quietly swapped for a cheaper or a larger
one, so which machine and which price were agreed to is never in doubt.

What is said about the cache is what is done about it: the same volume plan
drives the sentence shown and the volume attached, so a confirmation cannot
promise one thing while the rental does another. Nothing is recorded, verified
or sent until the operator has agreed.
"""

from typing import TYPE_CHECKING

from vast_engine.confirmation import Confirmation, confirmed
from vast_engine.offer_lookup import look_up_offer
from vast_engine.offer_validation import check_offer
from vast_engine.rent_live import check_live_offer
from vast_engine.rent_stages import carry_out
from vast_engine.rent_summary import summarise_rental
from vast_engine.rent_terms import MISSING, RentalTermsError, check_terms
from vast_engine.volume_action import require_means
from vast_engine.volume_plan import creates_volume
from vast_engine.volume_provisioning import capacity_offer

if TYPE_CHECKING:
    from vast_engine.rent_request import RentalRequest
    from vast_engine.state.resources import Resource
    from vast_engine.state_access import StateAccess
    from vast_engine.vast_client import VastClient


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
