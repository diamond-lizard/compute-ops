#!/usr/bin/env python3
# Test explicit search-mode selection and provider-owned filter validation.
"""A capacity or GPU quote search cannot accidentally require rental inputs."""

import pytest

from compute_ops.config.effective_values import EffectiveSettingError, Inputs
from compute_ops.config.search_inputs import (
    CapacitySearch,
    InstanceSearch,
    resolve_search,
)
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.vast.offer_query import Requirement, build_query

READ = {
    "retry": {
        "initial_backoff_seconds": 2,
        "max_backoff_seconds": 60,
        "max_attempts": 6,
    },
    "providers": {
        "vast": {"api_key_pass_entry": "private-reference"},
        "other": "CHANGE_ME",
    },
}
GPU = {"gpu_count": 1, "min_gpu_ram_gb": 12, "disk_gb": 25}


def test_capacity_search_ignores_instance_or_rental_values_and_scopes_provider() -> (
    None
):
    file = {**READ, "gpu_count": "CHANGE_ME", "mount_path": -1, "new_volume_gb": 8}
    found = resolve_search(
        Inputs(file, {}),
        provider="vast",
        capacity=True,
        filters=("vast.machine_id=20",),
    )
    assert isinstance(found, CapacitySearch)
    assert (found.size_gb, found.machine_id) == (8, 20)
    assert "private-reference" not in repr(found)


def test_instance_search_passes_explicit_filters_to_limited_query() -> None:
    file = {
        **READ,
        **GPU,
        "gpu_model": "CHANGE_ME",
        "new_volume_gb": 64,
        "mount_path": "/data",
    }
    ref = ResourceId("vast", "17")
    found = resolve_search(
        Inputs(file, {}),
        provider="vast",
        volume=ref,
        filters=(
            "vast.verified=false",
            "vast.machine_id=20",
            "vast.region=DE",
            "vast.min_reliability=0.9",
        ),
    )
    assert isinstance(found, InstanceSearch)
    assert found.volume == ref
    assert found.filters.gpu_name is None
    need = found.requirement
    query = build_query(
        Requirement(need.gpu_count, need.vram_per_gpu_gb, need.disk_gb),
        found.filters,
        limit=1,
    )
    assert query["verified"] == {"eq": False}
    assert query["machine_id"] == {"eq": 20}
    assert query["geolocation"] == {"in": ["DE"]}
    assert query["reliability"] == {"gte": 0.9}
    assert query["limit"] == 1


def test_search_requires_an_explicit_provider_and_rejects_conflicting_options() -> None:
    with pytest.raises(EffectiveSettingError, match="--provider"):
        resolve_search(Inputs({**READ, **GPU}, {}), provider="")
    with pytest.raises(
        EffectiveSettingError, match=r"providers\.vast\.api_key_pass_entry"
    ):
        resolve_search(Inputs({"retry": READ["retry"], **GPU}, {}), provider="vast")
    with pytest.raises(EffectiveSettingError, match="--volume-offers"):
        resolve_search(Inputs({}, {"disk_gb": 20}), provider="vast", capacity=True)
    with pytest.raises(EffectiveSettingError, match="--new-volume-gb"):
        resolve_search(Inputs({}, {"new_volume_gb": 20}), provider="vast")
    with pytest.raises(EffectiveSettingError, match="provider must match"):
        resolve_search(
            Inputs({}, {}), provider="vast", volume=ResourceId("other", "17")
        )
