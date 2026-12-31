#!/usr/bin/env python3
# Price, place and judge Vast volume capacity without proving more than was read.
"""Capacity on the instance's own machine and exact allocation; nothing is created."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.rental_selection_ports import VolumePorts
from compute_ops.core.rental_selection_types import Refusal, refuse
from compute_ops.providers.vast.capacity_quotes import (
    capacity_quotes,
    named_capacity_quote,
)
from compute_ops.providers.vast.offer_validation import (
    OfferGoneError,
    OfferUnsuitableError,
)
from compute_ops.providers.vast.rental_adapter_requests import whole
from compute_ops.providers.vast.vast_errors import VastApiError
from compute_ops.providers.vast.volume_identity import volume_level

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence
    from decimal import Decimal

    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_inventory import (
        VerificationLevel,
        VolumeInfo,
    )
    from compute_ops.providers.base.provider_observation import LookupResult
    from compute_ops.providers.base.provider_quotes import Quote, VolumeQuote
    from compute_ops.providers.vast.vast_client import VastClient

READ = (OfferGoneError, OfferUnsuitableError, VastApiError, ValueError)


def machine_of(extras: Mapping[str, Mapping[str, object]]) -> int | None:
    """Return the one positive machine the evidence names, else None."""
    machine = extras.get("vast", {}).get("machine_id")
    return machine if type(machine) is int and machine > 0 else None


def _cheapest(quotes: Sequence[VolumeQuote]) -> VolumeQuote:
    """Choose the cheapest eligible quote; none or duplicate handles refuse."""
    fit: list[tuple[Decimal, VolumeQuote]] = []
    for quote in quotes:
        hourly = quote.quoted_hourly
        if quote.ineligible_reason is None and hourly is not None:
            fit.append((hourly.amount, quote))
    if not fit or len({q.handle for _, q in fit}) != len(fit):
        refuse(Refusal.VOLUME, "no single eligible capacity offer exists")
    return min(fit, key=lambda pair: (pair[0], int(pair[1].handle)))[1]


def _capacity(
    client: VastClient, size: int, machine: int, named: str | None
) -> VolumeQuote:
    if named is None:
        return _cheapest(capacity_quotes(client, size, machine=machine))
    number = whole(named, "capacity offer")
    return named_capacity_quote(client, size, machine=machine, offer=number)


@dataclass(frozen=True, slots=True)
class Volumes:
    """Volume reads shaped for selection; nothing here sends or promotes proof."""

    client: VastClient

    def quote(self, offer: Quote, size: int, named: str | None) -> VolumeQuote:
        """Price capacity on the offer's machine; an unnamed ask takes the cheapest."""
        machine = machine_of(offer.extras)
        if machine is None:
            refuse(Refusal.VOLUME, "the instance offer names no usable machine")
        try:
            return _capacity(self.client, size, machine, named)
        except READ:
            refuse(Refusal.VOLUME, "the capacity offer could not be read exactly")

    def fits(self, info: VolumeInfo, offer: Quote) -> bool:
        """Fit needs a known size on the offer's own machine."""
        placed = machine_of(info.extras) == machine_of(offer.extras)
        return info.size_gb is not None and placed

    def level(self, evidence: VolumeInfo | VolumeQuote) -> VerificationLevel:
        """Claim identity proof for a live volume only, never for new capacity."""
        return volume_level(evidence)

    def ports(
        self, get_volume: Callable[[ResourceId], LookupResult[VolumeInfo]]
    ) -> VolumePorts:
        """Bind these reads and judgements; an existing volume is not rented."""
        return VolumePorts(
            get_volume, self.quote, self.fits, self.level, rents_existing=False
        )
