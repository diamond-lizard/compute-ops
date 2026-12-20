"""Reporting the offers that qualify, and never choosing one.

Searching and renting are separate acts. This reports what qualifies, cheapest
first, so that a listing is easy to read --- but the order is information and
nothing more. Nothing here selects an offer, not the cheapest and not by any
other rule: which machine to rent, at what price, is the operator's judgement.

When a volume is selected, mark offers on its machine so the operator can
see where it can be reused.
"""

from typing import TYPE_CHECKING

from compute_ops.providers.vast.offer_query import (
    OfferFilters,
    Requirement,
    build_query,
)
from compute_ops.providers.vast.offers import Offer, as_offer
from compute_ops.providers.vast.vast_offers import search_offers, search_volume_offers

if TYPE_CHECKING:
    from decimal import Decimal

    from compute_ops.providers.vast.vast_client import VastClient
    from compute_ops.providers.vast.vast_payloads import Record


def find_offers(
    client: VastClient,
    requirement: Requirement,
    filters: OfferFilters | None = None,
    volume_machine_id: int | None = None,
) -> list[Offer]:
    """Return every qualifying offer, cheapest first, having chosen none."""
    wanted = filters if filters is not None else OfferFilters()
    query = build_query(requirement, wanted)
    found = search_offers(client, query)
    offers = [as_offer(record, volume_machine_id) for record in found]
    return sorted(offers, key=price_of)


def find_volume_offers(
    client: VastClient, machine_id: int, size_gb: int
) -> list[Record]:
    """Return the volume capacity offered on one specific machine.

    Restricted to a machine because a volume can only ever be attached to an
    instance on the machine it was created on, so capacity anywhere else is not
    capacity this instance could use. The requested size is always sent as the
    allocation, never left to a default, because the hourly equivalent quoted
    depends on it.
    """
    query = {"machine_id": {"eq": machine_id}, "allocated_storage": size_gb}
    return search_volume_offers(client, query)


def price_of(offer: Offer) -> Decimal:
    """Return an offer's hourly price, for ordering a listing by it."""
    return offer.price_per_hour
