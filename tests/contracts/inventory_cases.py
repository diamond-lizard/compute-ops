#!/usr/bin/env python3
# Define the same account inventory scenarios independently of either backend.
"""Describe what can be seen, not what the provider should conclude."""

from dataclasses import dataclass

from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.provider_inventory import (
    InstanceInfo,
    InstanceState,
    VolumeInfo,
)
from compute_ops.providers.base.provider_rates import BandwidthRates


@dataclass(frozen=True, slots=True)
class InventoryCase:
    """Labels in traversal order, with independent inventory and state evidence."""

    labels: tuple[str | None, ...]
    complete: bool = True
    readable: bool = True
    state_known: bool = True


def fake_ref(kind: ResourceKind, index: int) -> ResourceId:
    """Use unrelated opaque names rather than decimal native IDs."""
    token = "pod" if kind is ResourceKind.INSTANCE else "disk"
    return ResourceId("testcloud", f"{token}_region:{index}")


def fake_instance(index: int, label: str | None, *, known: bool = True) -> InstanceInfo:
    """Wholly neutral inventory; no Vast response fields are needed."""
    return InstanceInfo(
        ref=fake_ref(ResourceKind.INSTANCE, index),
        label=label,
        state=InstanceState.RUNNING if known else InstanceState.UNKNOWN,
        raw_state="ONLINE" if known else "new-provider-state",
        message=None,
        started_at=None,
        endpoint=None,
        bandwidth=BandwidthRates(),
        extras={"testcloud": {"zone": "east"}},
    )


def fake_volume(index: int, label: str | None) -> VolumeInfo:
    """Model a regional volume with independently observed size and attachments."""
    return VolumeInfo(
        ref=fake_ref(ResourceKind.VOLUME, index),
        label=label,
        state="online",
        size_gb=32,
        attached_instances=(),
        extras={"testcloud": {"zone": "east"}},
    )
