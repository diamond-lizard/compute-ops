#!/usr/bin/env python3
# Join listed and recorded resources by provider, kind and native ID alone.
"""A label never changes which resource a row is; presence is by ID in any listing."""

from typing import TYPE_CHECKING

from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from collections.abc import Iterator

    from compute_ops.core.reports.inventory_results import (
        AccountInventory,
        KindResult,
        ProviderInventory,
    )
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_inventory import InstanceInfo, VolumeInfo

type Key = tuple[str, ResourceKind, str]
type Listing = KindResult[InstanceInfo | VolumeInfo]


def key_of(identity: ResourceId, kind: ResourceKind) -> Key:
    """Qualify a native ID by its provider and kind."""
    return (identity.provider, kind, identity.native_id)


def kinds(provider: ProviderInventory) -> Iterator[tuple[ResourceKind, Listing]]:
    """Pair each resource kind with what the provider listed for it."""
    yield ResourceKind.INSTANCE, provider.instances
    yield ResourceKind.VOLUME, provider.volumes


def live_rows(inventory: AccountInventory) -> dict[Key, str | None]:
    """Map every listed resource, complete or not, to its observed label."""
    return {
        key_of(row.ref, kind): row.label
        for provider in inventory.providers
        for kind, result in kinds(provider)
        for row in result.rows
    }
