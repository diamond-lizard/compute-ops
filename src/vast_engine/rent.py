"""Renting the one specific offer the operator named.

There is no default offer and no fallback. The offer named is looked up, checked
for the two things that would waste the rental outright, shown with its price
and what it means for the workflow's cache, and then accepted exactly as named.
It is never re-searched, and never quietly swapped for a cheaper or a larger
one, so which machine and which price were agreed to is never in doubt.

What is said about the cache is what is done about it: the same volume plan
drives the sentence shown and the volume attached, so a confirmation cannot
promise one thing while the rental does another.
"""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from vast_engine.confirmation import Confirmation, confirmed
from vast_engine.instance_creation import create_labelled_instance
from vast_engine.instance_shape import build_instance_shape
from vast_engine.offer_lookup import look_up_offer
from vast_engine.offer_query import Requirement
from vast_engine.offer_validation import check_offer
from vast_engine.rent_summary import summarise_rental
from vast_engine.state_records import InstanceRecord
from vast_engine.vast_client import VastClient
from vast_engine.volume_action import attachment_for, require_means
from vast_engine.volume_plan import VolumePlan


@dataclass(frozen=True)
class RentalRequest:
    """Everything renting one named offer needs, decided before anything is spent.

    The plan says what happens to the cache; the mount path and the means of
    creating a volume are only how that is carried out. Supplying means an
    intent has no use for is refused rather than ignored, since the operator is
    shown the intent and nothing else.
    """

    offer_id: int
    image: str
    requirement: Requirement
    volume_plan: VolumePlan
    mount_path: str | None = None
    provision_volume: Callable[[], int] | None = None


class RentalDeclinedError(Exception):
    """Raised when the operator was shown the offer and chose not to rent it."""

    def __init__(self, offer_id: int) -> None:
        """Record which offer was declined."""
        self.offer_id = offer_id
        super().__init__(f"offer {offer_id} was not confirmed; nothing was rented")


def rent_named_offer(
    client: VastClient,
    state_dir: Path,
    request: RentalRequest,
    confirmation: Confirmation,
) -> InstanceRecord:
    """Rent exactly the offer named, once the operator has confirmed it."""
    offer = look_up_offer(client, request.offer_id, request.requirement.disk_gb)
    check_offer(offer, request.requirement)
    require_means(request.volume_plan, request.mount_path, request.provision_volume)
    agreed = confirmed(
        f"rent offer {offer.offer_id} at ${offer.price_per_hour:.3f}/hour",
        summarise_rental(offer, request.volume_plan),
        confirmation,
    )
    if not agreed:
        raise RentalDeclinedError(request.offer_id)
    return create_labelled_instance(
        client,
        state_dir,
        offer.offer_id,
        offer.price_per_hour,
        shape_once_agreed(request),
        mount_path=request.mount_path,
    )


def shape_once_agreed(request: RentalRequest) -> dict[str, object]:
    """Return the instance to create, making its volume if that was the intent.

    Only reached after agreement: a volume made while the operator was still
    deciding would go on costing storage even if they said no.
    """
    attachment = attachment_for(
        request.volume_plan,
        request.mount_path,
        request.provision_volume,
    )
    return build_instance_shape(
        request.image,
        request.requirement.disk_gb,
        "",
        attachment,
    )
