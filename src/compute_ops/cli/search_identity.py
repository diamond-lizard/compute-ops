#!/usr/bin/env python3
# Imported by the search listings for the fields every offer carries.
"""Identify an offer and keep its provider-specific block intact."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from compute_ops.providers.base.provider_quotes import Quote, VolumeQuote


def offer_identity(offer: Quote | VolumeQuote) -> dict[str, object]:
    """Return the handle, eligibility and nested extras of one offer."""
    return {
        "provider": offer.provider,
        "id": offer.handle,
        "qualified_id": f"{offer.provider}:{offer.handle}",
        "ineligible_reason": offer.ineligible_reason,
        "extras": {name: dict(body) for name, body in offer.extras.items()},
    }
