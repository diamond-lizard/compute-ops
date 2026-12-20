"""Find eligible volume capacity on the selected rental machine.

A volume is created in its own right, with its own label and its own attempt,
and only then attached to the instance being rented. vast.ai will also create
one as part of creating an instance, which is not used here: a volume made that
way cannot be given a name, so nothing would tie it back to the attempt that
made it, and an interrupted attempt could never be traced.

Which machine is not decided here. The operator has already named the offer they
want; this only finds room on that machine and takes the cheapest that has it,
then checks that it is exactly the capacity the accepted terms were quoted for,
at the monthly rate and the hourly equivalent accepted. A capacity or rate that
differs is refused before anything is recorded or sent.
"""

from typing import TYPE_CHECKING

from compute_ops.core.native_ids import native_text
from compute_ops.providers.vast.offer_search import find_volume_offers
from compute_ops.providers.vast.rent_terms import volume_gb
from compute_ops.providers.vast.volume_capacity import choose_capacity, offer_id
from compute_ops.providers.vast.volume_rates import check_rates

if TYPE_CHECKING:
    from compute_ops.core.state.terms import Quote
    from compute_ops.providers.vast.vast_client import VastClient


class CapacityChangedError(Exception):
    """Raised when the capacity on offer is not the capacity that was quoted."""

    def __init__(self, quoted: str, offered: str) -> None:
        """Record which capacity the terms were for and which is on offer."""
        self.quoted = quoted
        self.offered = offered
        message = (
            f"the accepted volume terms are for capacity offer {quoted}, but "
            f"the cheapest adequate capacity on the machine is now {offered}. "
            f"Nothing has been rented: have the terms confirmed again"
        )
        super().__init__(message)


def capacity_offer(client: VastClient, machine_id: int, quote: Quote) -> int:
    """Return the capacity offer to create from, once it matches the quote.

    The requested size travels with every search, since the hourly equivalent
    quoted depends on it.
    """
    size = volume_gb(quote)
    offers = find_volume_offers(client, machine_id, size)
    chosen = choose_capacity(offers, machine_id, size)
    capacity = offer_id(chosen)
    if native_text(capacity) != quote.handle:
        raise CapacityChangedError(quote.handle, native_text(capacity))
    check_rates(chosen, quote)
    return capacity
