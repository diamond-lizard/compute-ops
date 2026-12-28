#!/usr/bin/env python3
# Imported by search and rent to name the machine behind an offer.
"""A provider puts its machine number in its own block of an offer's extras."""

from typing import TYPE_CHECKING

from compute_ops.core.state.blacklist_types import Machine

if TYPE_CHECKING:
    from compute_ops.providers.base.provider_quotes import Quote, VolumeQuote


def quote_machine(offer: Quote | VolumeQuote) -> Machine | None:
    """Return the offer's machine, or None where it names no usable one."""
    number = offer.extras.get(offer.provider, {}).get("machine_id")
    if not isinstance(number, int):
        return None
    try:
        return Machine(offer.provider, number)
    except TypeError, ValueError:  # a bool, not positive, or too large to store
        return None
