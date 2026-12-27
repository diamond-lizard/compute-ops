#!/usr/bin/env python3
# Map one Vast instance offer to provider-neutral quote evidence.
"""Preserve quote identity, pricing units and distinct host disk capacity."""

from typing import TYPE_CHECKING

from compute_ops.providers.base.provider_quotes import Quote
from compute_ops.providers.base.provider_rates import BandwidthRates, RateAvailability
from compute_ops.providers.vast.host_verification import host_verification
from compute_ops.providers.vast.offers import MEGABYTES_PER_GIGABYTE
from compute_ops.providers.vast.quote_prices import published_rate
from compute_ops.providers.vast.vast_errors import MalformedResponseError
from compute_ops.providers.vast.vast_payloads import text_under, whole_number_under
from compute_ops.providers.vast.wire_numbers import approximate, exact

if TYPE_CHECKING:
    from compute_ops.providers.base.provider_filters import Requirement
    from compute_ops.providers.vast.vast_payloads import Record

DESCRIPTION = "decode a Vast instance quote"


def _problem(
    record: Record,
    need: Requirement,
    gpu_count: int,
    vram: float,
    *,
    interruptible: bool,
) -> str | None:
    if interruptible:
        return "interruptible offer"
    if gpu_count < need.gpu_count or vram < need.vram_per_gpu_gb:
        return "GPU configuration does not meet the requirements"
    space = exact(record.get("disk_space"))
    if space is None or space < need.disk_gb:
        return "insufficient or unverified host disk capacity"
    return None


def instance_quote(record: Record, need: Requirement) -> Quote:
    """Read exact offer identity and mark missing or unsuitable terms ineligible."""
    handle = whole_number_under(record, "ask_contract_id", DESCRIPTION)
    reported_id = whole_number_under(record, "id", DESCRIPTION)
    machine = whole_number_under(record, "machine_id", DESCRIPTION)
    if handle <= 0 or handle != reported_id or machine <= 0:
        raise MalformedResponseError(
            DESCRIPTION, "invalid or contradictory offer identity"
        )
    bid = record.get("is_bid")
    gpu = text_under(record, "gpu_name", DESCRIPTION)
    gpu_count = whole_number_under(record, "num_gpus", DESCRIPTION)
    ram_mb = approximate(record.get("gpu_ram"))
    if (
        not isinstance(bid, bool)
        or not gpu.strip()
        or gpu_count <= 0
        or ram_mb is None
        or ram_mb <= 0
    ):
        raise MalformedResponseError(DESCRIPTION, "unreadable GPU or bid details")
    vram = ram_mb / MEGABYTES_PER_GIGABYTE
    hourly = published_rate(record, "dph_total", "hour")
    inbound = published_rate(record, "inet_down_cost", "GB")
    outbound = published_rate(record, "inet_up_cost", "GB")
    problem = _problem(record, need, gpu_count, vram, interruptible=bid)
    if hourly is None or inbound is None or outbound is None:
        problem = problem or "unpublished or invalid price terms"
    return Quote(
        provider="vast",
        handle=str(handle),
        gpu_model=gpu,
        gpu_count=gpu_count,
        vram_per_gpu_gb=vram,
        hourly_price=hourly or RateAvailability.UNKNOWN,
        interruptible=bid,
        bandwidth=BandwidthRates(
            inbound=inbound or RateAvailability.UNKNOWN,
            outbound=outbound or RateAvailability.UNKNOWN,
        ),
        extras={"vast": _details(record, machine)},
        ineligible_reason=problem,
    )


def _details(record: Record, machine: int) -> dict[str, object]:
    location = record.get("geolocation")
    return {
        "machine_id": machine,
        "location": location if isinstance(location, str) else None,
        "verification": host_verification(record),
        "reliability": approximate(record.get("reliability")),
        "disk_space": exact(record.get("disk_space")),
        "inet_down_cost": exact(record.get("inet_down_cost")),
        "inet_up_cost": exact(record.get("inet_up_cost")),
    }
