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

from compute_ops.providers.vast.vast_payloads import Record, optional_number

MEGABYTES_PER_GIGABYTE = 1024


@dataclass(frozen=True)
class Offer:
    """What renting one specific offer would give, and what it would cost."""

    offer_id: int
    price_per_hour: float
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
    inet_down_cost: float | None = None
    inet_up_cost: float | None = None


def as_offer(record: Record, volume_machine_id: int | None = None) -> Offer:
    """Return one of vast.ai's raw offer records as an offer.

    Memory is reported per GPU and in megabytes by the API, and thought about in
    gigabytes by everyone else, so it is converted once, here.
    """
    machine_id = whole(record, "machine_id")
    return Offer(
        offer_id=whole(record, "id"),
        price_per_hour=number(record, "dph_total"),
        gpu_name=str(record.get("gpu_name", "unknown")),
        gpu_count=whole(record, "num_gpus"),
        gpu_ram_gb=number(record, "gpu_ram") / MEGABYTES_PER_GIGABYTE,
        disk_space_gb=number(record, "disk_space"),
        machine_id=machine_id,
        reliability=number(record, "reliability"),
        verified=str(record.get("verification", "")) == "verified",
        location=str(record.get("geolocation", "unknown")),
        interruptible=bool(record.get("is_bid", False)),
        on_volume_machine=machine_id == volume_machine_id,
        inet_down_cost=optional_number(record, "inet_down_cost"),
        inet_up_cost=optional_number(record, "inet_up_cost"),
    )


def number(record: Record, key: str) -> float:
    """Return a numeric field, or zero where vast.ai reported nothing usable."""
    value = record.get(key)
    if isinstance(value, bool) or not isinstance(value, int | float):
        return 0.0
    return float(value)


def whole(record: Record, key: str) -> int:
    """Return a whole-number field, or zero where there is nothing usable."""
    return int(number(record, key))
