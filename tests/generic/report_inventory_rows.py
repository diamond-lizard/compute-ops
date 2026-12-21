#!/usr/bin/env python3
# Build minimal provider rows for account-wide inventory tests.
"""Only the reference is meaningful; every other observed fact is left unknown."""

from compute_ops.core.reports.inventory_types import InventoryBatch
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_inventory import (
    InstanceInfo,
    InstanceState,
    VolumeInfo,
)
from compute_ops.providers.base.provider_rates import BandwidthRates


def inst(provider: str, native: str) -> InstanceInfo:
    """Describe a running instance with only its reference known."""
    return InstanceInfo(
        ref=ResourceId(provider, native),
        label=None,
        state=InstanceState.RUNNING,
        raw_state=None,
        message=None,
        started_at=None,
        endpoint=None,
        bandwidth=BandwidthRates(),
        extras={},
    )


def vol(provider: str, native: str) -> VolumeInfo:
    """Describe a volume with only its reference known."""
    return VolumeInfo(
        ref=ResourceId(provider, native),
        label=None,
        state=None,
        size_gb=None,
        attached_instances=None,
        extras={},
    )


def batch[T](*rows: T, complete: bool = True) -> InventoryBatch[T]:
    """Wrap rows with their absence coverage."""
    return InventoryBatch(rows, complete)
