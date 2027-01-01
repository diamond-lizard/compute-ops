#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_vast_zero_rate_volume.py
"""Published zero volume rates stay zero through a later run's recovery."""

from typing import TYPE_CHECKING

from state_fixtures import viewed
from vast_rental_wire_support import ROOM
from vast_volume_create_support import FRESH, attempts, rig_of, sent
from vast_volume_create_wire import LOST, VOLUMES

from compute_ops.core.rent_delivery_types import Status as Delivered
from compute_ops.core.rent_types import Status

if TYPE_CHECKING:
    from pathlib import Path

    from vast_rental_adapter_support import Rig

FREE = {**ROOM, "storage_cost": 0, "storage_total_cost": 0}
SAVED = "SELECT price_per_gb_month, quoted_hourly FROM volume_terms"


def saved(rig: Rig) -> list[tuple[str, str]]:
    with viewed(rig.access.root) as db:
        return [tuple(row) for row in db.execute(SAVED)]


def test_a_free_volume_whose_reply_was_lost_is_recovered_at_zero(
    tmp_path: Path,
) -> None:
    rig, wire = rig_of(tmp_path)
    wire.rooms = [FREE]
    wire.volume_reply, wire.listed = LOST, False
    first = rig.rent(FRESH).delivery
    assert first is not None
    assert first.status is Delivered.UNRESOLVED_VOLUME
    assert saved(rig) == [("0", "0")]
    wire.listed = True
    assert rig.rent().status is Status.BLOCKED
    assert attempts(rig) == [("volume", "confirmed", "55")]
    assert saved(rig) == [("0", "0")]
    assert sent(wire) == [("PUT", VOLUMES), ("DELETE", VOLUMES)]
