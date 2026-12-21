#!/usr/bin/env python3
# Read the Vast account by exact label and report the target actually observed.
"""Instances use the strict inventory; volume matches stay with the typed adapter."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.resources import Target
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_observation import ExactMatch, Inconclusive
from compute_ops.providers.vast.instance_inventory import find_instance_info
from compute_ops.providers.vast.volume_inventory import find_volume_info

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


@dataclass(frozen=True, slots=True)
class VastAttemptLookup:
    """Read-only exact-label lookups on one Vast account."""

    client: VastClient

    def observe(self, kind: ResourceKind, label: str) -> LookupResult[Target]:
        """Send only reads; a volume never matches until the adapter can prove it."""
        if kind is ResourceKind.INSTANCE:
            return _observed(find_instance_info(self.client, label), kind)
        return _observed(find_volume_info(self.client, label), kind)
