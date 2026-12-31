#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_vast_volume_create_refusals.py
"""A volume which cannot be proven new is not attached, resent or deleted."""

from functools import partial
from typing import TYPE_CHECKING

import pytest
from vast_rental_wire_support import answer
from vast_volume_create_support import FRESH, attempts, hold, rig_of, sent
from vast_volume_create_wire import LOST, VOLUMES

from compute_ops.core.rent_delivery_types import Status as Delivered
from compute_ops.core.rental_selection_types import Refusal, SelectionError

if TYPE_CHECKING:
    from pathlib import Path

# What the wire shows differently; "held" records the new ID locally meanwhile.
CASES: dict[str, dict[str, object]] = {
    "reply names another ID": {
        "volume_reply": answer({"success": True, "volume_name": "V.56"})
    },
    "another carries the name": {"twin": {"id": 56}},
    "another machine": {"changes": {"machine_id": 21}},
    "another machine, lost": {"changes": {"machine_id": 21}, "volume_reply": LOST},
    "row has a second name": {"changes": {"name": "other"}},
    "recorded locally": {"held": True},
    "recorded locally, lost": {"held": True, "volume_reply": LOST},
    "not listed": {"listed": False},
}


@pytest.mark.parametrize("script", CASES.values(), ids=CASES)
def test_an_unproven_volume_stays_unresolved(
    tmp_path: Path, script: dict[str, object]
) -> None:
    rig, wire = rig_of(tmp_path)
    vars(wire).update(script)
    if "held" in script:
        wire.meanwhile = partial(hold, rig.access.root)
    done = rig.rent(FRESH).delivery
    assert done is not None
    assert done.status is Delivered.UNRESOLVED_VOLUME
    assert sent(wire) == [("PUT", VOLUMES)]
    assert attempts(rig) == [("volume", "unclear", None)]


def test_an_unreadable_instance_volume_list_stops_the_create(tmp_path: Path) -> None:
    rig, wire = rig_of(tmp_path)
    wire.record = {"id": 5, "label": "other", "actual_status": "running"}
    with pytest.raises(SelectionError, match="could not be shown free") as caught:
        rig.rent(FRESH)
    assert caught.value.reason is Refusal.VOLUME
    assert not wire.sent("PUT")


def test_a_capacity_quote_whose_prices_disagree_sends_nothing(tmp_path: Path) -> None:
    rig, wire = rig_of(tmp_path)
    wire.rooms[0]["storage_total_cost"] = 0.5
    with pytest.raises(SelectionError, match="no single eligible capacity offer"):
        rig.rent(FRESH)
    assert not wire.sent("PUT")
