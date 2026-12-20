"""Finding somewhere on one machine to put a volume, and how it gets attached.

Choosing capacity here is not the kind of choice this project leaves to the
operator. Which machine to rent, and at what price per hour, is theirs and is
never decided automatically; where on that already-chosen machine the storage
comes from is a detail of carrying out what they asked for. The cheapest
adequate capacity on that machine is taken, and what it costs is stated before
the rental is confirmed. Capacity that publishes no storage rate is never
guessed at: there is nothing to state or to order by.
"""

from typing import TYPE_CHECKING

from compute_ops.providers.vast.vast_payloads import whole_number_under
from compute_ops.providers.vast.wire_numbers import exact

if TYPE_CHECKING:
    from collections.abc import Sequence
    from decimal import Decimal

    from compute_ops.providers.vast.vast_payloads import Record


class NoVolumeCapacityError(Exception):
    """Raised when a machine has no room for a volume of the size configured."""

    def __init__(self, machine_id: int, size_gb: int) -> None:
        """Record which machine had no room, and how much was wanted."""
        self.machine_id = machine_id
        self.size_gb = size_gb
        message = (
            f"machine {machine_id} is offering no volume capacity of {size_gb}GB "
            f"or more. Nothing has been rented: either name an offer on another "
            f"machine, or configure a smaller volume"
        )
        super().__init__(message)


class StorageRateMissingError(Exception):
    """Raised when capacity that would fit publishes no usable storage rate."""

    def __init__(self, offer_id: int) -> None:
        """Record which capacity offer gave no rate to order or quote by."""
        self.offer_id = offer_id
        message = (
            f"volume capacity offer {offer_id} publishes no storage rate. "
            f"Nothing has been rented: a price that is not stated is never "
            f"assumed to be zero"
        )
        super().__init__(message)


def choose_capacity(offers: Sequence[Record], machine_id: int, size_gb: int) -> Record:
    """Return the volume offer to create a volume from, cheapest first."""
    roomy = [offer for offer in offers if fits(offer, size_gb)]
    if not roomy:
        raise NoVolumeCapacityError(machine_id, size_gb)
    return min(roomy, key=storage_cost)


def offer_id(offer: Record) -> int:
    """Return a volume offer's own identifier, as vast.ai reports it."""
    return whole_number_under(offer, "id", "read a volume capacity offer")


def fits(offer: Record, size_gb: int) -> bool:
    """Return whether one volume offer has room for the size configured."""
    space = exact(offer.get("disk_space"))
    return space is not None and space >= size_gb


def storage_cost(offer: Record) -> Decimal:
    """Return what an offer charges for storage, for ordering by it only."""
    cost = exact(offer.get("storage_cost"))
    if cost is None or cost < 0:
        raise StorageRateMissingError(offer_id(offer))
    return cost
