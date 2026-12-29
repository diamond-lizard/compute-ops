#!/usr/bin/env python3
# Imported by the search command to list instance quotes.
"""Translate provider-neutral instance quotes into listing fields."""

from typing import TYPE_CHECKING

from compute_ops.cli.search_identity import offer_identity
from compute_ops.cli.search_listing import Listing
from compute_ops.core.quote_machine import quote_machine
from compute_ops.core.reports.report_json_terms import rate_object
from compute_ops.core.reports.report_markdown_costs import rate_text

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from compute_ops.providers.base.provider_quotes import Quote

_HEADS = (
    *("Offer", "GPU", "GPUs", "VRAM GB", "Price", "Inbound", "Outbound"),
    *("Interruptible", "Ineligible"),
)


def _record(quote: Quote) -> dict[str, object]:
    return offer_identity(quote) | {
        "gpu_model": quote.gpu_model,
        "gpu_count": quote.gpu_count,
        "vram_per_gpu_gb": quote.vram_per_gpu_gb,
        "hourly_price": rate_object(quote.hourly_price),
        "inbound": rate_object(quote.bandwidth.inbound),
        "outbound": rate_object(quote.bandwidth.outbound),
        "interruptible": quote.interruptible,
    }


def _cells(quote: Quote) -> tuple[object, ...]:
    return (
        f"{quote.provider}:{quote.handle}",
        quote.gpu_model,
        quote.gpu_count,
        quote.vram_per_gpu_gb,
        rate_text(quote.hourly_price),
        rate_text(quote.bandwidth.inbound),
        rate_text(quote.bandwidth.outbound),
        "yes" if quote.interruptible else "no",
        quote.ineligible_reason,
    )


def quote_listing(request: Mapping[str, object], quotes: Sequence[Quote]) -> Listing:
    """List instance quotes under the request they answer."""
    return Listing(
        "quotes",
        request,
        tuple(map(_record, quotes)),
        _HEADS,
        tuple(map(_cells, quotes)),
        tuple(quote.extras for quote in quotes),
        tuple(map(quote_machine, quotes)),
    )
