#!/usr/bin/env python3
# Resolve instance and capacity search settings before any provider I/O.
"""A search uses its own settings, never rental defaults or implicit volume work."""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from compute_ops.config.effective_values import EffectiveSettingError, Setting
from compute_ops.config.gpu_inputs import (
    gpu_model,
    gpu_requirement,
    instance_options_supplied,
)
from compute_ops.config.read_access import (
    ReadAccess,
    read_access,
    require_read_provider,
)
from compute_ops.config.scalar_types import positive_integer
from compute_ops.providers.vast.search_filters import parse_search_filters

if TYPE_CHECKING:
    from collections.abc import Sequence

    from compute_ops.config.effective_values import Inputs
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_filters import Requirement
    from compute_ops.providers.vast.offer_query import OfferFilters


_CAPACITY = Setting(
    "new_volume_gb", positive_integer, "expected a positive integer", "--new-volume-gb"
)


@dataclass(frozen=True, slots=True)
class InstanceSearch:
    """Search instance offers compatible with an optional existing volume."""

    access: ReadAccess
    requirement: Requirement
    filters: OfferFilters
    volume: ResourceId | None


@dataclass(frozen=True, slots=True)
class CapacitySearch:
    """Search capacity at the explicit allocation, without creating anything."""

    access: ReadAccess
    size_gb: int
    machine_id: int | None


def resolve_search(
    inputs: Inputs,
    *,
    provider: str,
    capacity: bool = False,
    filters: Sequence[str] = (),
    volume: ResourceId | None = None,
) -> InstanceSearch | CapacitySearch:
    """Choose one search mode from explicit selectors, then validate its subset."""
    require_read_provider(provider)
    if capacity and (volume is not None or instance_options_supplied(inputs)):
        key = "search"
        raise EffectiveSettingError(
            key, "instance options are not valid for capacity", "--volume-offers"
        )
    if not capacity and _CAPACITY.path in inputs.overrides:
        raise EffectiveSettingError(
            _CAPACITY.path, "requires capacity search", _CAPACITY.option
        )
    if volume is not None and volume.provider != provider:
        key = "volume"
        raise EffectiveSettingError(
            key, "provider must match the search provider", "--volume"
        )
    narrowing = parse_search_filters(filters, capacity=capacity)
    access = read_access(inputs, provider)
    if capacity:
        return CapacitySearch(access, inputs.require(_CAPACITY), narrowing.machine_id)
    return InstanceSearch(
        access,
        gpu_requirement(inputs),
        replace(narrowing, gpu_name=gpu_model(inputs)),
        volume,
    )
