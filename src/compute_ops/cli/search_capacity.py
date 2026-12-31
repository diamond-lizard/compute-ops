#!/usr/bin/env python3
# Imported by the search command to list volume offers.
"""Translate capacity for sale into listing fields, never as live volumes."""

from typing import TYPE_CHECKING

from compute_ops.cli.search_identity import offer_identity
from compute_ops.cli.search_listing import Listing
from compute_ops.core.quote_machine import quote_machine
from compute_ops.core.reports.report_json_terms import rate_object
from compute_ops.core.reports.report_markdown_costs import rate_text

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from compute_ops.providers.base.provider_quotes import VolumeQuote

_HEADS = (
    *("Volume offer", "Requested GiB", "Capacity GiB", "Storage rate"),
    *("Quoted hourly", "Ineligible"),
)


def _record(offer: VolumeQuote) -> dict[str, object]:
    hourly = offer.quoted_hourly
    return offer_identity(offer) | {
        "requested_gb": offer.requested_gb,
        "capacity_gb": offer.capacity_gb,
        "storage_rate": rate_object(offer.storage_rate),
        "quoted_hourly": None if hourly is None else rate_object(hourly),
    }


def _cells(offer: VolumeQuote) -> tuple[object, ...]:
    hourly = offer.quoted_hourly
    return (
        f"{offer.provider}:{offer.handle}",
        offer.requested_gb,
        offer.capacity_gb,
        rate_text(offer.storage_rate),
        None if hourly is None else rate_text(hourly),
        offer.ineligible_reason,
    )


def volume_listing(
    request: Mapping[str, object], offers: Sequence[VolumeQuote]
) -> Listing:
    """List capacity for sale under the request it answers."""
    return Listing(
        "volume_offers",
        request,
        tuple(map(_record, offers)),
        _HEADS,
        tuple(map(_cells, offers)),
        tuple(offer.extras for offer in offers),
        tuple(map(quote_machine, offers)),
    )
