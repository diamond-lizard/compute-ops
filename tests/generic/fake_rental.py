"""Building rental requests and offer answers for the renting tests."""

import json

from vast_engine.offer_query import Requirement
from vast_engine.rent import RentalRequest
from vast_engine.volume_plan import VolumeIntent, VolumePlan

SUITABLE = {
    "id": 77,
    "ask_contract_id": 77,
    "machine_id": 20,
    "num_gpus": 1,
    "gpu_ram": 24576,
    "dph_total": 0.4,
    "is_bid": False,
    "disk_space": 500.0,
}
CREATED = '{"success": true, "new_contract": 4242}'


def offer_answer(**changes: object) -> str:
    """Return a lookup answer for one offer, with any fields changed."""
    return json.dumps({"offers": [{**SUITABLE, **changes}]})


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
    }
    return RentalRequest(**defaults | changes)  # type: ignore[arg-type]


def needing(gpu_count: int = 1, gpu_ram_gb: float = 21.0) -> Requirement:
    """Return what the work needs of a machine, for a refusal test."""
    return Requirement(gpu_count=gpu_count, gpu_ram_gb=gpu_ram_gb, disk_gb=64)
