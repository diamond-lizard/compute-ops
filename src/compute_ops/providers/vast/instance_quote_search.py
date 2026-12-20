#!/usr/bin/env python3
# Bind marketplace search and named rechecks to the explicit disk allocation.
"""Only a matching Vast offer can satisfy a named quote request."""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.providers.vast.instance_quotes import instance_quote
from compute_ops.providers.vast.offer_query import Requirement as VastRequirement
from compute_ops.providers.vast.offer_query import build_query
from compute_ops.providers.vast.offer_validation import OfferGoneError
from compute_ops.providers.vast.vast_errors import MalformedResponseError
from compute_ops.providers.vast.vast_offers import search_offers
from compute_ops.providers.vast.vast_payloads import whole_number_under

if TYPE_CHECKING:
    from compute_ops.providers.base.provider_filters import Requirement
    from compute_ops.providers.base.provider_quotes import Quote
    from compute_ops.providers.vast.offer_query import OfferFilters
    from compute_ops.providers.vast.vast_client import VastClient


def _require_disk(need: Requirement) -> None:
    if isinstance(need.disk_gb, bool) or need.disk_gb <= 0:
        message = "instance disk allocation must be positive"
        raise ValueError(message)


def named_instance_quote(client: VastClient, offer_id: int, need: Requirement) -> Quote:
    """Require a single exact returned identity, even after a named server filter."""
    _require_disk(need)
    if isinstance(offer_id, bool) or offer_id <= 0:
        message = "expected a positive Vast offer identifier"
        raise ValueError(message)
    rows = search_offers(
        client,
        {
            "ask_contract_id": {"eq": offer_id},
            "allocated_storage": need.disk_gb,
            "limit": 5,
        },
    )
    if not rows:
        raise OfferGoneError(offer_id)
    description = "recheck a named Vast instance quote"
    if len(rows) != 1:
        raise MalformedResponseError(description, "expected one exact offer")
    quote = instance_quote(rows[0], need)
    if quote.handle != str(offer_id):
        raise MalformedResponseError(
            description, "returned offer does not match the request"
        )
    return quote


def instance_quotes(
    client: VastClient,
    need: Requirement,
    filters: OfferFilters,
    *,
    limit: int,
    volume_machine: int | None = None,
) -> list[Quote]:
    """Apply Vast machine compatibility before sending the limited search."""
    _require_disk(need)
    if volume_machine is not None:
        if filters.machine_id not in (None, volume_machine):
            return []
        filters = replace(filters, machine_id=volume_machine)
    query = build_query(
        VastRequirement(need.gpu_count, need.vram_per_gpu_gb, need.disk_gb),
        filters,
        limit,
    )
    rows = search_offers(client, query)
    if volume_machine is not None:
        rows = [
            row
            for row in rows
            if whole_number_under(row, "machine_id", "check placement")
            == volume_machine
        ]
    return [instance_quote(row, need) for row in rows[:limit]]
