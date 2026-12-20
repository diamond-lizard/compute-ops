#!/usr/bin/env python3
# Bind the capacity quote and its exact two-field price to one requested size.
"""Keep capacity for sale separate from a live volume and its billed amounts."""

from typing import TYPE_CHECKING

from compute_ops.providers.base.provider_quotes import VolumeQuote
from compute_ops.providers.base.provider_rates import RateAvailability
from compute_ops.providers.vast.offer_validation import (
    OfferGoneError,
    OfferUnsuitableError,
)
from compute_ops.providers.vast.quote_prices import published_rate, volume_prices_agree
from compute_ops.providers.vast.vast_errors import MalformedResponseError
from compute_ops.providers.vast.vast_offers import search_volume_offers
from compute_ops.providers.vast.vast_payloads import whole_number_under
from compute_ops.providers.vast.wire_numbers import exact

if TYPE_CHECKING:
    from compute_ops.providers.vast.vast_client import VastClient
    from compute_ops.providers.vast.vast_payloads import Record

DESCRIPTION = "decode a Vast volume quote"


def _capacity_size(size_gb: int) -> None:
    if isinstance(size_gb, bool) or size_gb <= 0:
        message = "volume allocation must be positive"
        raise ValueError(message)


def capacity_quote(record: Record, size_gb: int) -> VolumeQuote:
    """Report incomplete rates or contradictory pricing without inventing a zero."""
    _capacity_size(size_gb)
    handle = whole_number_under(record, "id", DESCRIPTION)
    machine = whole_number_under(record, "machine_id", DESCRIPTION)
    if handle <= 0 or machine <= 0:
        raise MalformedResponseError(
            DESCRIPTION, "invalid capacity or machine identifier"
        )
    space = exact(record.get("disk_space"))
    capacity = int(space) if space is not None and 0 <= space < 1 << 63 else None
    monthly = published_rate(record, "storage_cost", "GB/month")
    hourly = published_rate(record, "storage_total_cost", "hour")
    problem = None
    if monthly is None or hourly is None:
        problem = "unpublished or invalid volume price terms"
    elif not volume_prices_agree(monthly.amount, hourly.amount, size_gb):
        problem = "monthly and hourly prices disagree for the requested allocation"
    elif capacity is None or capacity < size_gb:
        problem = "insufficient or unverified volume capacity"
    return VolumeQuote(
        provider="vast",
        handle=str(handle),
        capacity_gb=capacity,
        requested_gb=size_gb,
        storage_rate=monthly or RateAvailability.UNKNOWN,
        quoted_hourly=hourly,
        extras={"vast": {"machine_id": machine}},
        ineligible_reason=problem,
    )


def capacity_quotes(
    client: VastClient, size_gb: int, *, machine: int | None = None
) -> list[VolumeQuote]:
    """Request exact allocation both globally and during machine-specific rechecks."""
    _capacity_size(size_gb)
    query: dict[str, object] = {"allocated_storage": size_gb}
    if machine is not None:
        query["machine_id"] = {"eq": machine}
    rows = search_volume_offers(client, query)
    quotes = [capacity_quote(row, size_gb) for row in rows]
    return [
        quote
        for quote in quotes
        if machine is None or quote.extras["vast"]["machine_id"] == machine
    ]


def named_capacity_quote(
    client: VastClient, size_gb: int, *, machine: int, offer: int
) -> VolumeQuote:
    """Recheck an exact eligible capacity quote without substituting another."""
    matches = [
        quote
        for quote in capacity_quotes(client, size_gb, machine=machine)
        if quote.handle == str(offer)
    ]
    if not matches:
        raise OfferGoneError(offer)
    if len(matches) != 1:
        raise MalformedResponseError(DESCRIPTION, "duplicate capacity offer identifier")
    selected = matches[0]
    if selected.ineligible_reason is not None:
        raise OfferUnsuitableError(offer, selected.ineligible_reason)
    return selected
