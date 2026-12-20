"""What the work itself needs of a machine, and what the operator prefers.

The two are kept apart on purpose. A requirement is not negotiable: an offer
failing it cannot run the work at all, so it applies to every search and is
checked again against any offer named directly. A preference narrows a search
only when it is asked for --- which offers an operator is interested in is a
question they answer when they search, never a standing setting.
"""

from dataclasses import dataclass

from compute_ops.providers.vast.offers import MEGABYTES_PER_GIGABYTE

ON_DEMAND = "ondemand"


@dataclass(frozen=True)
class Requirement:
    """What a machine must have for the work to run on it at all."""

    gpu_count: int
    gpu_ram_gb: float
    disk_gb: int


@dataclass(frozen=True)
class OfferFilters:
    """What an operator is looking for, beyond what the work itself requires."""

    gpu_name: str | None = None
    gpu_count: int | None = None
    min_gpu_ram_gb: float | None = None
    verified: bool | None = None
    min_reliability: float | None = None
    region: str | None = None
    machine_id: int | None = None


def build_query(
    requirement: Requirement,
    filters: OfferFilters,
    limit: int = 100,
) -> dict[str, object]:
    """Return the query for one marketplace search.

    Only steady, on-demand pricing is asked for: an interruptible offer would
    lose a run outright when someone outbid it, and nothing here could resume
    one. The disk size travels with the query too, because vast.ai quotes a
    price that includes storage, so asking without it would quote for a disk
    nobody wanted.
    """
    query: dict[str, object] = {
        "type": ON_DEMAND,
        "num_gpus": {"gte": max(requirement.gpu_count, filters.gpu_count or 0)},
        "gpu_ram": {"gte": ram_in_megabytes(requirement, filters)},
        "rentable": {"eq": True},
        "allocated_storage": requirement.disk_gb,
        "limit": limit,
    }
    query.update(narrowing(filters))
    return query


def narrowing(filters: OfferFilters) -> dict[str, object]:
    """Return only the filters the operator actually asked for.

    Verified hosts are asked for with the documented boolean field, because
    the string-valued ``verification`` field answers the same question
    wrongly: asking it for ``"verified"`` still returns deverified hosts,
    as calling the real API established. Every filter here is one vast.ai
    demonstrably applies; none is trusted from its name alone.
    """
    asked: dict[str, object] = {}
    if filters.gpu_name is not None:
        asked["gpu_name"] = {"eq": filters.gpu_name}
    if filters.verified is not None:
        asked["verified"] = {"eq": filters.verified}
    if filters.min_reliability is not None:
        asked["reliability"] = {"gte": filters.min_reliability}
    if filters.region is not None:
        asked["geolocation"] = {"in": [filters.region]}
    if filters.machine_id is not None:
        asked["machine_id"] = {"eq": filters.machine_id}
    return asked


def ram_in_megabytes(requirement: Requirement, filters: OfferFilters) -> int:
    """Return the memory floor in the megabytes vast.ai's API expects.

    A preference can only ask for more than the requirement, never less: asking
    for less would produce offers the work cannot actually run on.
    """
    wanted = max(requirement.gpu_ram_gb, filters.min_gpu_ram_gb or 0.0)
    return int(wanted * MEGABYTES_PER_GIGABYTE)
