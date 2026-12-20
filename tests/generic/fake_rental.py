"""Building rental requests, accepted terms and offer answers for renting tests."""

import json
from decimal import Decimal

from fake_access import LABEL

from compute_ops.core.state.rental import MountLevel
from compute_ops.core.state.terms import (
    Applicability,
    Bandwidth,
    InstanceTerms,
    Quote,
    VolumeTerms,
)
from compute_ops.core.volume_plan import VolumeIntent, VolumePlan
from compute_ops.providers.vast.offer_query import Requirement
from compute_ops.providers.vast.rent_request import RentalRequest
from compute_ops.providers.vast.rent_terms import RentalSettings, RentalTerms

SUITABLE = {
    "id": 77,
    "ask_contract_id": 77,
    "machine_id": 20,
    "num_gpus": 1,
    "gpu_ram": 24576,
    "dph_total": 0.4,
    "inet_down_cost": 0.01,
    "is_bid": False,
    "disk_space": 500.0,
}
CREATED = '{"success": true, "new_contract": 4242}'
ROOM = {
    "id": 333,
    "machine_id": 20,
    "disk_space": 4096.0,
    "storage_cost": 0.045,
    "storage_total_cost": 0.008,
}
CAPACITY = json.dumps({"offers": [ROOM]})
MADE = '{"success": true, "volume_name": "V.1"}'
MADE_VOLUME_ID = 99
LISTED = json.dumps(
    {"volumes": [{"id": MADE_VOLUME_ID, "machine_id": 20, "name": LABEL}]}
)
INSTANCE = Quote(
    "77",
    "USD",
    InstanceTerms(
        64,
        Decimal("0.4"),
        Bandwidth(Applicability.PUBLISHED, Decimal("0.01"), "GB"),
        Bandwidth(Applicability.NOT_APPLICABLE),
    ),
)
VOLUME = Quote("333", "USD", VolumeTerms(128, Decimal("0.045"), Decimal("0.008")))
SETTINGS = RentalSettings(2, 3, 30, 600, MountLevel.EXACT, 120)
FIRST = VolumePlan(VolumeIntent.CREATE_VOLUME)


def offer_answer(**changes: object) -> str:
    """Return a lookup answer for one offer, with any fields changed."""
    return json.dumps({"offers": [{**SUITABLE, **changes}]})


def room_answer(**changes: object) -> str:
    """Return a volume capacity answer for one offer, with any fields changed."""
    return json.dumps({"offers": [{**ROOM, **changes}]})


def terms(*, volume: bool = False) -> RentalTerms:
    """Return the exact accepted terms, with a volume's only when one is made."""
    return RentalTerms(INSTANCE, VOLUME if volume else None, SETTINGS)


def request(**changes: object) -> RentalRequest:
    """Return a rental request for that offer, with any fields changed.

    A rental with no cache by default, since most of these tests are about
    something other than the volume and that is the one intent needing nothing
    supplied alongside it.
    """
    defaults: dict[str, object] = {
        "offer_id": 77,
        "image": "pytorch/pytorch:2.4.1",
        "requirement": Requirement(gpu_count=1, gpu_ram_gb=21.0, disk_gb=64),
        "volume_plan": VolumePlan(VolumeIntent.DO_NOT_CREATE_VOLUME),
        "terms": terms(),
    }
    return RentalRequest(**defaults | changes)  # type: ignore[arg-type]


def needing(gpu_count: int = 1, gpu_ram_gb: float = 21.0) -> Requirement:
    """Return what the work needs of a machine, for a refusal test."""
    return Requirement(gpu_count=gpu_count, gpu_ram_gb=gpu_ram_gb, disk_gb=64)
