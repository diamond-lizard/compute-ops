"""A guard that no volume intent can be added and then left unwired.

An intent nobody handled is still a perfectly valid value, so a case added later
and forgotten would not fail anywhere. Every member is walked here, against a
table that must name each one, and each is rented under through the coordinator.
"""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from rent_delivery_support import FRESH, MOUNT
from rent_lifecycle_support import Fresh, Voices, rent_at
from rental_selection_support import EXISTING, POLICY
from rental_selection_terms_support import ASK
from resource_fixtures import adopted

from compute_ops.core.rent_types import Status
from compute_ops.core.volume_plan import (
    VolumeIntent,
    VolumePlan,
    creates_volume,
    describe_plan,
)
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.rental_selection_types import RentalSelection

# Every intent, and whether renting under it ends with a volume attached.
ATTACHES: dict[VolumeIntent, bool] = {
    VolumeIntent.REUSE: True,
    VolumeIntent.FRESH_ELSEWHERE: True,
    VolumeIntent.FRESH_BY_REQUEST: True,
    VolumeIntent.CREATE_VOLUME: True,
    VolumeIntent.DO_NOT_CREATE_VOLUME: False,
}
ATTACH_OLD = replace(MOUNT, existing=EXISTING)
USE = replace(ASK, policy=replace(POLICY, attachment=ATTACH_OLD))


def selection_for(intent: VolumeIntent) -> RentalSelection:
    """Name the request the coordinator sees for an intent: existing, fresh or none."""
    if intent is VolumeIntent.REUSE:
        return USE
    return ASK if intent is VolumeIntent.DO_NOT_CREATE_VOLUME else FRESH


def test_the_table_here_covers_every_intent_there_is() -> None:
    assert set(ATTACHES) == set(VolumeIntent)


def test_every_intent_is_described_to_the_operator_in_its_own_words() -> None:
    plans = [
        VolumePlan(i, existing_volume_id=9, existing_machine_id=20)
        for i in VolumeIntent
    ]
    described = {describe_plan(plan) for plan in plans}
    assert len(described) == len(VolumeIntent)
    assert all(sentence.startswith("Volume:") for sentence in described)
    assert all("None" not in sentence for sentence in described)


@pytest.mark.parametrize("intent", list(VolumeIntent))
def test_every_intent_can_be_rented_under_and_does_what_the_table_says(
    tmp_path: Path, intent: VolumeIntent
) -> None:
    site = Fresh(parent=tmp_path, port=None)
    if intent is VolumeIntent.REUSE:
        adopted(site.bound, EXISTING.native_id, ResourceKind.VOLUME)
    result = rent_at(site, Voices(site.bound.root), selection=selection_for(intent))
    (order,) = site.instance_orders
    assert result.status is Status.RENTED
    assert (order.volume is not None) is ATTACHES[intent]
    assert bool(site.volume_orders) is creates_volume(intent)
    assert (order.volume == EXISTING) is (intent is VolumeIntent.REUSE)
