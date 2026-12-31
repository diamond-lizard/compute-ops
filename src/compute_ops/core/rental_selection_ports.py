#!/usr/bin/env python3
# Name what the adapter supplies and refuse an impossible request before any I/O.
"""Inspection is pure: nothing here reads the network or local state."""

from dataclasses import dataclass
from math import isfinite
from typing import TYPE_CHECKING

from compute_ops.core.guest_path import is_requestable_mount_path
from compute_ops.core.rental_selection_capacity import new_size
from compute_ops.core.rental_selection_types import Refusal, refuse

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from compute_ops.core.rental_selection_capacity import Confirmed
    from compute_ops.core.rental_selection_types import PreparedRental, RentalSelection
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_failures import ProviderFailure
    from compute_ops.providers.base.provider_filters import Requirement
    from compute_ops.providers.base.provider_inventory import (
        VerificationLevel,
        VolumeInfo,
    )
    from compute_ops.providers.base.provider_observation import LookupResult
    from compute_ops.providers.base.provider_quotes import Quote, VolumeQuote
    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(frozen=True, slots=True)
class VolumePorts:
    """The selected provider's read-only volume operations, as typed callables."""

    get_volume: Callable[[ResourceId], LookupResult[VolumeInfo]]
    quote_volume: Callable[[Quote, int, str | None], VolumeQuote]
    volume_fits: Callable[[VolumeInfo, Quote], bool]
    verification_level: Callable[[VolumeInfo | VolumeQuote], VerificationLevel]
    new_volume_provable: Callable[[], bool]  # could a new one be shown free?
    rents_existing: bool


@dataclass(frozen=True, slots=True)
class SelectionPorts:
    """Everything selection reads; ``volatile`` names cosmetic provider fields."""

    name: str
    supports_volumes: bool
    check_access: Callable[[], VerifiedAccount | ProviderFailure]
    get_quote: Callable[[str, Requirement], Quote]
    list_ssh_keys: Callable[[], Sequence[str]]
    read_key: Callable[[], str]
    volumes: VolumePorts | None = None
    volatile: frozenset[str] = frozenset()


def _attachment(ports: SelectionPorts, request: RentalSelection) -> None:
    att = request.policy.attachment
    named = (request.new_volume_gb, request.volume_offer)
    if att is None:
        if any(item is not None for item in named):
            refuse(Refusal.INPUT, "a volume size or offer needs an attachment")
        return
    if not is_requestable_mount_path(att.path):
        refuse(
            Refusal.INPUT,
            "the mount path must be one canonical absolute path without U+FFFD",
        )
    if not ports.supports_volumes:
        refuse(Refusal.CAPABILITY, f"{ports.name} does not support volumes")
    if att.existing is None:
        new_size(request)
    elif any(item is not None for item in named):
        refuse(Refusal.INPUT, "an existing volume cannot also be created")
    elif att.existing.provider != ports.name:
        refuse(Refusal.INPUT, "the volume must belong to the instance's provider")


def inspect_request(
    ports: SelectionPorts,
    request: RentalSelection,
    accepted: PreparedRental | None,
    fresh: Confirmed | None,
) -> None:
    """Refuse an impossible or inconsistent request before any network access."""
    need, vram = request.need, request.need.vram_per_gpu_gb
    counts = (need.gpu_count, need.disk_gb)
    if any(isinstance(n, bool) or n < 1 for n in counts) or not isfinite(vram):
        refuse(Refusal.INPUT, "GPU count, memory and disk must be positive and finite")
    if vram <= 0 or not request.image or request.instance.provider != ports.name:
        refuse(Refusal.INPUT, "need a positive GPU memory, an image and one provider")
    _attachment(ports, request)
    if accepted is not None and accepted.request != request:
        refuse(Refusal.INPUT, "the request differs from the accepted one")
    choice = None if accepted is None else accepted.volume
    own = choice is not None and choice.offer is not None and choice.attach is None
    if fresh is not None and not (own and fresh.rental_id):
        refuse(Refusal.INPUT, "a confirmed fresh volume needs its rental and offer")
    if fresh is not None and fresh.volume.provider != ports.name:
        refuse(Refusal.INPUT, "the confirmed volume must belong to the provider")
