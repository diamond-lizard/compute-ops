#!/usr/bin/env python3
# Check volume choice: live fit, proof level, fresh terms and no substitution.
"""Run with make pytest; the fakes answer from values and never create anything."""

from dataclasses import replace

import pytest
from rental_selection_market_support import BASIS, BUSY, NEW, USE, choose, refused
from rental_selection_support import EXISTING, capacity, mounted, rate, volume
from rental_selection_terms_support import FakeVolumes

from compute_ops.core.rental_selection_types import Refusal
from compute_ops.core.state.rental import MountLevel
from compute_ops.providers.base.provider_inventory import VerificationLevel as Level
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
)


def test_an_existing_volume_is_a_private_snapshot_at_the_strongest_level() -> None:
    weak = replace(USE, policy=mounted(MountLevel.ATTACHMENT, EXISTING))
    first = choose(FakeVolumes(), weak)
    assert first is not None
    assert (first.attach, first.level) == (EXISTING, Level.EXACT_IDENTITY)
    assert first.info == volume()
    later = FakeVolumes(level=Level.ATTACHMENT_AND_MOUNT)
    assert refused(later, weak, replace(BASIS, accepted=first)) is Refusal.VOLUME


@pytest.mark.parametrize(
    "fake",
    [
        FakeVolumes(seen=ExactMatch(BUSY)),
        FakeVolumes(seen=ExactMatch(volume(attached_instances=None))),
        FakeVolumes(seen=CompleteNegative()),
        FakeVolumes(seen=Inconclusive.FAILED_READ),
        FakeVolumes(fits=False),
        FakeVolumes(level=Level.ATTACHMENT_AND_MOUNT),
    ],
)
def test_an_unusable_volume_is_refused(fake: FakeVolumes) -> None:
    assert refused(fake) is Refusal.VOLUME


def test_an_accepted_offer_is_rechecked_by_handle_without_fallback() -> None:
    first = FakeVolumes()
    accepted = choose(first, replace(NEW, volume_offer="333"))
    assert accepted is not None
    assert accepted.terms is not None
    assert (accepted.terms.handle, first.asked) == ("333", ["333"])
    cheaper = FakeVolumes(
        offered=capacity(handle="444", storage_rate=rate("0.01", "GB/month"))
    )
    assert refused(cheaper, NEW, replace(BASIS, accepted=accepted)) is Refusal.VOLUME
    assert cheaper.asked == ["333"]


@pytest.mark.parametrize(
    "changes",
    [
        {"storage_rate": rate("0.045", "GB/hour")},
        {"capacity_gb": 100},
        {"capacity_gb": None},
        {"requested_gb": 64},
        {"ineligible_reason": "no room"},
    ],
)
def test_unusable_capacity_is_refused(changes: dict[str, object]) -> None:
    assert refused(FakeVolumes(offered=capacity(**changes)), NEW) is Refusal.VOLUME


@pytest.mark.parametrize(
    "changes",
    [
        {"storage_rate": rate("0.05", "GB/month")},
        {"quoted_hourly": rate("0.009", "hour")},
    ],
)
def test_changed_capacity_terms_veto_an_accepted_offer(
    changes: dict[str, object],
) -> None:
    basis = replace(BASIS, accepted=choose(FakeVolumes(), NEW))
    fake = FakeVolumes(offered=capacity(**changes))
    assert refused(fake, NEW, basis) is Refusal.CHANGED


def test_a_confirmed_fresh_volume_is_checked_without_new_capacity() -> None:
    accepted = choose(FakeVolumes(), NEW)
    fake = FakeVolumes()
    chosen = choose(fake, NEW, replace(BASIS, accepted=accepted), EXISTING)
    assert chosen is not None
    assert (chosen.attach, chosen.offer == capacity()) == (EXISTING, True)
    assert fake.asked == []
