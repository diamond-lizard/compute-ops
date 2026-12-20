"""Tests for turning what an operator wants into a marketplace query."""

from compute_ops.providers.vast.offer_query import (
    OfferFilters,
    Requirement,
    build_query,
)


def needing(gpu_count: int = 1, gpu_ram_gb: float = 12.0) -> Requirement:
    """Return what the work needs of a machine."""
    return Requirement(gpu_count=gpu_count, gpu_ram_gb=gpu_ram_gb, disk_gb=64)


def test_nothing_narrows_a_search_unless_it_was_asked_for() -> None:
    query = build_query(needing(), OfferFilters())
    assert "gpu_name" not in query
    assert "verified" not in query
    assert "verification" not in query
    assert "reliability" not in query
    assert "geolocation" not in query
    assert "machine_id" not in query


def test_each_narrowing_the_operator_asks_for_is_applied() -> None:
    filters = OfferFilters(
        gpu_name="RTX_4090",
        gpu_count=4,
        min_gpu_ram_gb=48.0,
        verified_only=True,
        min_reliability=0.99,
        region="US",
        machine_id=88,
    )
    query = build_query(needing(), filters)
    assert query["gpu_name"] == {"eq": "RTX_4090"}
    assert query["num_gpus"] == {"gte": 4}
    assert query["gpu_ram"] == {"gte": 49152}
    assert query["verified"] == {"eq": True}
    assert query["reliability"] == {"gte": 0.99}
    assert query["geolocation"] == {"in": ["US"]}
    assert query["machine_id"] == {"eq": 88}
