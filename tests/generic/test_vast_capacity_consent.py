#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_vast_capacity_consent.py
"""A new volume takes only an eligible offer, at exactly the terms confirmed."""

import json
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from vast_rental_wire_support import ROOM
from vast_volume_create_support import FRESH, attempts, rig_of, sent
from vast_volume_create_wire import VOLUMES

from compute_ops.core.rent_types import Status
from compute_ops.core.rental_selection_types import Refusal, SelectionError
from compute_ops.providers.vast.quote_prices import volume_prices_agree

if TYPE_CHECKING:
    from pathlib import Path

UNREAD = "the capacity offer could not be read exactly"
CHEAP = {**ROOM, "id": 334, "storage_cost": 0.039375, "storage_total_cost": 0.007}
SMALL = {**CHEAP, "disk_space": 100.0}
SKEWED = {**ROOM, "id": 335, "storage_total_cost": 0.001}
UNPRICED = {**ROOM, "id": 336, "storage_cost": None, "storage_total_cost": 0.001}
NAMELESS = {name: value for name, value in CHEAP.items() if name != "id"}


def test_cheaper_ineligible_offers_are_skipped_in_a_mixed_search(
    tmp_path: Path,
) -> None:
    rig, wire = rig_of(tmp_path)
    wire.rooms = [SMALL, SKEWED, UNPRICED, dict(ROOM)]
    assert rig.rent(FRESH).status is Status.RENTED
    assert sent(wire) == [("PUT", VOLUMES), ("PUT", "/api/v0/asks/77/")]
    assert json.loads(wire.sent("PUT")[0].body or b"{}")["id"] == 333


def test_an_offer_without_an_id_is_not_passed_over_for_another(
    tmp_path: Path,
) -> None:
    rig, wire = rig_of(tmp_path)
    wire.rooms = [NAMELESS, dict(ROOM)]
    with pytest.raises(SelectionError) as caught:
        rig.rent(FRESH)
    assert (caught.value.reason, str(caught.value)) == (Refusal.VOLUME, UNREAD)
    assert sent(wire) == []


@pytest.mark.parametrize("hourly", [0.00800004, 0.00799996], ids=["up", "down"])
def test_a_change_within_the_price_tolerance_still_needs_new_consent(
    tmp_path: Path, hourly: float
) -> None:
    assert volume_prices_agree(Decimal("0.045"), Decimal(str(hourly)), 128)
    rig, wire = rig_of(tmp_path)
    moved = [{**ROOM, "storage_total_cost": hourly}]
    result = rig.rent(FRESH, change=lambda _: setattr(wire, "rooms", moved))
    assert result.status is Status.STALE
    assert "volume capacity offer changed (quoted_hourly)" in result.detail
    assert sent(wire) == []
    assert attempts(rig) == []


@pytest.mark.parametrize("field", ["storage_cost", "storage_total_cost"])
def test_volume_terms_lost_after_consent_create_nothing(
    tmp_path: Path, field: str
) -> None:
    rig, wire = rig_of(tmp_path)
    moved = [{**ROOM, field: None}]
    with pytest.raises(SelectionError) as caught:
        rig.rent(FRESH, change=lambda _: setattr(wire, "rooms", moved))
    assert (caught.value.reason, str(caught.value)) == (Refusal.VOLUME, UNREAD)
    assert sent(wire) == []
    assert attempts(rig) == []
