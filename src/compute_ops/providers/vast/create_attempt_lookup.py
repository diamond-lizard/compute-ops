#!/usr/bin/env python3
# Read the Vast account by exact label and report the target actually observed.
"""Instances use the strict inventory; volume matches stay with the typed adapter."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.resources import Target
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.provider_observation import ExactMatch, Inconclusive
from compute_ops.providers.vast.instance_inventory import (
    find_instance_info,
    get_instance_info,
)
from compute_ops.providers.vast.volume_inventory import (
    find_volume_info,
    get_volume_info,
)

if TYPE_CHECKING:
    from compute_ops.providers.base.provider_inventory import InstanceInfo, VolumeInfo
    from compute_ops.providers.base.provider_observation import LookupResult
    from compute_ops.providers.vast.vast_client import VastClient


def _observed(
    found: LookupResult[InstanceInfo | VolumeInfo], kind: ResourceKind
) -> LookupResult[Target]:
    """Keep the observed ID and label; never fill in a label that was not seen."""
    if not isinstance(found, ExactMatch):
        return found
    info = found.value
    if info.label is None:
        return Inconclusive.LABELS_UNAVAILABLE
    return ExactMatch(Target(info.ref, kind, info.label))


def read_vast_label(
    client: VastClient, kind: ResourceKind, native_id: str
) -> LookupResult[str | None]:
    """Read one ID; a live resource answers with its label, or None without one."""
    ref = ResourceId("vast", native_id)
    read = get_instance_info if kind is ResourceKind.INSTANCE else get_volume_info
    try:
        found = read(client, ref)
    except ValueError:
        return Inconclusive.FAILED_READ
    if not isinstance(found, ExactMatch):
        return found
    return ExactMatch(found.value.label or None)


@dataclass(frozen=True, slots=True)
class VastAttemptLookup:
    """Read-only exact-label lookups and ID reads on one Vast account."""

    client: VastClient

    def read_label(
        self, kind: ResourceKind, native_id: str
    ) -> LookupResult[str | None]:
        """Send only reads; report one ID's label state."""
        return read_vast_label(self.client, kind, native_id)

    def observe(self, kind: ResourceKind, label: str) -> LookupResult[Target]:
        """Send only reads; a volume never matches until the adapter can prove it."""
        if kind is ResourceKind.INSTANCE:
            return _observed(find_instance_info(self.client, label), kind)
        return _observed(find_volume_info(self.client, label), kind)
