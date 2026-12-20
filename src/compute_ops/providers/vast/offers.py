"""One marketplace offer, in the terms an operator chooses between.

vast.ai answers with far more about an offer than anyone needs to decide; this
is the part that bears on the decision --- the hourly price and how dearly its
host sells bandwidth --- plus the two things this project must check before
accepting one: whether it is interruptible, and how large it is.

The machine an offer belongs to is here because a persistent volume cannot move
between machines: which machine an offer sits on is what decides whether an
existing cache can be used again.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.providers.vast.vast_errors import MalformedResponseError
from compute_ops.providers.vast.vast_payloads import (
    Record,
    optional_number,
    whole_number_under,
)
from compute_ops.providers.vast.wire_numbers import exact

if TYPE_CHECKING:
    from decimal import Decimal

MEGABYTES_PER_GIGABYTE = 1024


@dataclass(frozen=True)
class Offer:
    """What renting one specific offer would give, and what it would cost."""

    offer_id: int
    price_per_hour: Decimal
    gpu_name: str
    gpu_count: int
    gpu_ram_gb: float
    disk_space_gb: float
    machine_id: int
    reliability: float
    verified: bool
    location: str
    interruptible: bool
    on_volume_machine: bool = False
    # None means vast.ai publishes no rate at all: a state worth keeping
    # distinct from a zero rate, which genuinely costs nothing.
    inet_down_cost: Decimal | None = None
    inet_up_cost: Decimal | None = None


def as_offer(record: Record, volume_machine_id: int | None = None) -> Offer:
    """Return one of vast.ai's raw offer records as an offer.

    Memory is reported per GPU and in megabytes by the API, and thought about in
    gigabytes by everyone else, so it is converted once, here.
    """
    description = "read an instance offer"
    machine_id = whole_number_under(record, "machine_id", description)
    price = exact(record.get("dph_total"))
    if price is None or price < 0:
        raise MalformedResponseError(
            description, "'dph_total' is not a supported price"
        )
    return Offer(
        offer_id=whole_number_under(record, "id", description),
        price_per_hour=price,
        gpu_name=str(record.get("gpu_name", "unknown")),
        gpu_count=whole_number_under(record, "num_gpus", description),
        gpu_ram_gb=number(record, "gpu_ram") / MEGABYTES_PER_GIGABYTE,
        disk_space_gb=number(record, "disk_space"),
        machine_id=machine_id,
        reliability=number(record, "reliability"),
        verified=str(record.get("verification", "")) == "verified",
        location=str(record.get("geolocation", "unknown")),
        interruptible=bool(record.get("is_bid", False)),
        on_volume_machine=machine_id == volume_machine_id,
        inet_down_cost=exact(record.get("inet_down_cost")),
        inet_up_cost=exact(record.get("inet_up_cost")),
    )


def number(record: Record, key: str) -> float:
    """Return a numeric field, or zero where vast.ai reported nothing usable."""
    observed = optional_number(record, key)
    return 0.0 if observed is None else observed
