#!/usr/bin/env python3
# Share request, accepted-quote, refusal and volume fakes for selection tests.
"""Helpers call real selection code with provider answers scripted from values."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import pytest
from rental_selection_support import NEED, POLICY, PROVIDER, capacity, key, volume
from state_support import ACCOUNT

from compute_ops.core.rental_selection_ports import VolumePorts
from compute_ops.core.rental_selection_prices import instance_terms
from compute_ops.core.rental_selection_types import (
    PreparedRental,
    RentalSelection,
    SelectionError,
)
from compute_ops.core.state.terms import InstanceTerms
from compute_ops.core.state.transactions import Stamp
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_inventory import VerificationLevel
from compute_ops.providers.base.provider_observation import ExactMatch

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.rental_selection_types import Refusal, VolumeChoice
    from compute_ops.providers.base.provider_inventory import VolumeInfo
    from compute_ops.providers.base.provider_observation import LookupResult
    from compute_ops.providers.base.provider_quotes import Quote, VolumeQuote

ASK = RentalSelection(
    instance=ResourceId(PROVIDER, "77"), need=NEED, image="img", policy=POLICY
)


def terms_of(quote: Quote) -> InstanceTerms:
    found = instance_terms(quote, NEED).terms
    assert isinstance(found, InstanceTerms)
    return found


def held(quote: Quote, choice: VolumeChoice | None = None) -> PreparedRental:
    return PreparedRental(
        request=ASK,
        policy=POLICY,
        observed=Stamp("0" * 32, 1),
        proof=ACCOUNT,
        key=key("a"),
        offer=quote,
        terms=instance_terms(quote, NEED),
        volume=choice,
    )


def refusal(call: Callable[[], object]) -> Refusal:
    with pytest.raises(SelectionError) as caught:
        call()
    return caught.value.reason


@dataclass(slots=True)
class FakeVolumes:
    """Live volume answers and capacity quotes from values; requests recorded."""

    seen: LookupResult[VolumeInfo] = field(default_factory=lambda: ExactMatch(volume()))
    offered: VolumeQuote = field(default_factory=capacity)
    fits: bool = True
    level: VerificationLevel = VerificationLevel.EXACT_IDENTITY
    asked: list[str | None] = field(default_factory=list)

    def get_volume(self, _ref: ResourceId) -> LookupResult[VolumeInfo]:
        """Answer the scripted observation, whatever volume was asked for."""
        return self.seen

    def quote_volume(
        self, _quote: Quote, _size_gb: int, offer: str | None = None
    ) -> VolumeQuote:
        """Answer the scripted capacity, recording the offer handle requested."""
        self.asked.append(offer)
        return self.offered

    def volume_fits(self, _info: VolumeInfo, _quote: Quote) -> bool:
        """Answer the scripted placement verdict."""
        return self.fits

    def verification_level(self, _item: VolumeInfo | VolumeQuote) -> VerificationLevel:
        """Answer the scripted highest supported level."""
        return self.level

    def ports(self) -> VolumePorts:
        """Return the typed callables of this fake."""
        fits, level = self.volume_fits, self.verification_level
        read, quote = self.get_volume, self.quote_volume
        return VolumePorts(read, quote, fits, level, lambda: True, rents_existing=True)
