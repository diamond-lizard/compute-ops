"""Finding where this workflow's volume will be made on the machine to rent on.

A volume is created in its own right, with its own label and its own attempt,
and only then attached to the instance being rented. vast.ai will also create
one as part of creating an instance, which is not used here: a volume made that
way cannot be given a name, so nothing would tie it back to the attempt that
made it, and an interrupted attempt could never be traced.

Which machine is not decided here. The operator has already named the offer they
want; this only finds room on that machine and takes the cheapest that has it,
then checks that it is exactly the capacity the accepted terms were quoted for.
A capacity that differs is refused before anything is recorded or sent.
"""

from typing import TYPE_CHECKING

from vast_engine.native_ids import native_text
from vast_engine.offer_search import find_volume_offers
from vast_engine.volume_capacity import choose_capacity

if TYPE_CHECKING:
    from vast_engine.vast_client import VastClient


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


def capacity_offer(
    client: VastClient,
    machine_id: int,
    handle: str,
    size_gb: int,
) -> int:
    """Return the capacity offer to create from, once it matches the quote."""
    offers = find_volume_offers(client, machine_id)
    capacity = choose_capacity(offers, machine_id, size_gb)
    if native_text(capacity) != handle:
        raise CapacityChangedError(handle, native_text(capacity))
    return capacity
