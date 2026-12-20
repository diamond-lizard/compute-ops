#!/usr/bin/env python3
# Validate rental selectors before resolving settings for a paid path.
"""A stored size or mount path never grants consent to allocate or attach."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.config.effective_values import EffectiveSettingError
from compute_ops.config.operation_fields import NEW_VOLUME_GB
from compute_ops.config.read_access import require_read_provider

if TYPE_CHECKING:
    from compute_ops.config.effective_values import Inputs
    from compute_ops.providers.base.identity import ResourceId


@dataclass(frozen=True, slots=True)
class RentRequest:
    """Explicit rental selectors and providers required by recovery evidence."""

    offer: ResourceId
    volume: ResourceId | None = None
    create_volume: bool = False
    volume_offer: ResourceId | None = None
    recovery_providers: tuple[str, ...] = ()


def validate_rent_selection(inputs: Inputs, request: RentRequest) -> None:
    """Reject incompatible modes and cross-provider attachment requests."""
    key = "volume"
    provider = request.offer.provider
    require_read_provider(provider)
    if request.volume is not None and request.create_volume:
        raise EffectiveSettingError(
            key, "cannot combine existing and new volume", "--volume"
        )
    if request.volume_offer is not None and not request.create_volume:
        raise EffectiveSettingError(
            key, "a named capacity offer requires creation", "--volume-offer"
        )
    if not request.create_volume and NEW_VOLUME_GB.path in inputs.overrides:
        raise EffectiveSettingError(
            NEW_VOLUME_GB.path, "requires --create-volume", NEW_VOLUME_GB.option
        )
    for attachment in (request.volume, request.volume_offer):
        if attachment is not None and attachment.provider != provider:
            raise EffectiveSettingError(key, "provider must match the instance quote")
