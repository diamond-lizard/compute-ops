#!/usr/bin/env python3
# Model account inventory without adopting any Vast wire conventions.
"""An independent in-memory provider for contract scenarios."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
)

if TYPE_CHECKING:
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_inventory import InstanceInfo, VolumeInfo
    from compute_ops.providers.base.provider_observation import LookupResult


def _problem(*, readable: bool, complete: bool) -> Inconclusive | None:
    if not readable:
        return Inconclusive.FAILED_READ
    if not complete:
        return Inconclusive.INCOMPLETE_INVENTORY
    return None


def _by_label[T: (InstanceInfo, VolumeInfo)](
    rows: tuple[T, ...], label: str
) -> LookupResult[T]:
    matches = tuple(row for row in rows if row.label == label)
    if len(matches) > 1:
        return Inconclusive.AMBIGUOUS_MATCH
    if any(row.label is None for row in rows):
        return Inconclusive.LABELS_UNAVAILABLE
    return ExactMatch(matches[0]) if matches else CompleteNegative()


@dataclass(frozen=True, slots=True)
class FakeProvider:
    """Store neutral rows with opaque IDs and independent visibility controls."""

    instances: tuple[InstanceInfo, ...] = ()
    volumes: tuple[VolumeInfo, ...] = ()
    readable: bool = True
    complete: bool = True
    instance_state_known: bool = True

    def find_by_label(self, label: str) -> LookupResult[InstanceInfo]:
        """Return unique instance evidence only when inventory proves it."""
        issue = _problem(readable=self.readable, complete=self.complete)
        if issue is not None:
            return issue
        found = _by_label(self.instances, label)
        if isinstance(found, ExactMatch) and not self.instance_state_known:
            return Inconclusive.INCOMPLETE_INVENTORY
        return found

    def find_volume_by_label(self, label: str) -> LookupResult[VolumeInfo]:
        """Resolve exact names only from complete visible inventory."""
        issue = _problem(readable=self.readable, complete=self.complete)
        return _by_label(self.volumes, label) if issue is None else issue

    def get_volume(self, ref: ResourceId) -> LookupResult[VolumeInfo]:
        """Return the matching scoped volume, never a similarly named one."""
        issue = _problem(readable=self.readable, complete=self.complete)
        if issue is not None:
            return issue
        matched = next((volume for volume in self.volumes if volume.ref == ref), None)
        return CompleteNegative() if matched is None else ExactMatch(matched)
