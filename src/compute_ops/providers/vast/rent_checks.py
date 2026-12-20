#!/usr/bin/env python3
# Revalidate the accepted terms of the next creation while the writer is held.
"""A rental dispatches its volume first when it makes one, else its instance."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.providers.vast.rent_live import recheck_offer
from compute_ops.providers.vast.rent_terms import volume_gb
from compute_ops.providers.vast.volume_provisioning import capacity_offer

if TYPE_CHECKING:
    from compute_ops.core.state.terms import Quote
    from compute_ops.providers.vast.rent_request import RentalRequest
    from compute_ops.providers.vast.rent_terms import RentalTerms
    from compute_ops.providers.vast.vast_client import VastClient


@dataclass(frozen=True, slots=True)
class Fresh:
    """The storage to create first: its accepted terms, size and capacity offer."""

    quote: Quote
    size_gb: int
    capacity: int


def first_quote(terms: RentalTerms, *, creates: bool) -> Quote:
    """Return the accepted terms of whichever creation is dispatched first."""
    if creates and terms.volume is not None:
        return terms.volume
    return terms.instance


def revalidate(
    client: VastClient,
    request: RentalRequest,
    terms: RentalTerms,
    machine_id: int,
    *,
    creates: bool,
) -> Fresh | None:
    """Check the first creation's live offer against its accepted terms.

    The instance offer must still carry its accepted rate, bandwidth and room,
    even when a fresh volume is made first, so a changed offer is refused
    before a volume that would then be kept is created. A fresh volume's
    capacity is searched for again and must still carry the accepted handle
    and both accepted rates. Anything else refuses.
    """
    recheck_offer(client, request, terms, None)
    if creates and terms.volume is not None:
        quote = terms.volume
        capacity = capacity_offer(client, machine_id, quote)
        return Fresh(quote, volume_gb(quote), capacity)
    return None
