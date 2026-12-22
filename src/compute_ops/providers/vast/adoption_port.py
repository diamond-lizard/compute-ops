#!/usr/bin/env python3
# Read one Vast instance or volume for adoption: exact, complete, never writing.
"""Typed lookups only; a hidden label is evidence, and no live rate is invented."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.adoption_types import Exposure
from compute_ops.core.state.resources import Target
from compute_ops.core.state.schema import StateError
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

type Seen = LookupResult[InstanceInfo | VolumeInfo]


def _target(found: Seen, kind: ResourceKind) -> LookupResult[Target]:
    """Turn an exact, named observation into a target; anything else passes on."""
    if not isinstance(found, ExactMatch):
        return found
    info = found.value
    if not info.label:
        return Inconclusive.LABELS_UNAVAILABLE
    return ExactMatch(Target(info.ref, kind, info.label))


def _read(client: VastClient, kind: ResourceKind, ref: ResourceId) -> Seen:
    """Read one exact ID of the kind; a malformed one raises ValueError."""
    if kind is ResourceKind.INSTANCE:
        return get_instance_info(client, ref)
    return get_volume_info(client, ref)


@dataclass(frozen=True, slots=True)
class VastAdoptionPort:
    """The account's own client, used only to read.

    Vast volume names are not verified unique, so a label lookup for a volume
    never reports a single match, even when exactly one visible row carries it.
    """

    client: VastClient

    @property
    def provider(self) -> str:
        """Name the provider whose account this port reads."""
        return "vast"

    def find(self, kind: ResourceKind, native_id: str) -> LookupResult[Target]:
        """Read one exact ID, refusing an ID that is not a positive whole number."""
        try:
            found = _read(self.client, kind, ResourceId("vast", native_id))
        except ValueError as error:
            message = f"{kind.value} {native_id!r} is not a valid Vast identifier"
            raise StateError(message) from error
        return _target(found, kind)

    def find_label(self, kind: ResourceKind, label: str) -> LookupResult[Target]:
        """Look one exact label up in the complete, unfiltered inventory."""
        if kind is ResourceKind.INSTANCE:
            return _target(find_instance_info(self.client, label), kind)
        return _target(find_volume_info(self.client, label), kind)

    def exposure(self, kind: ResourceKind, native_id: str) -> Exposure:
        """Report no rate: no Vast read here establishes a live hourly price.

        An instance's quoted price and a volume's storage rate are unknown in
        every inventory read, and an offer's total is a quote, never live.
        """
        del kind, native_id
        return Exposure()
