#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_vast_volume_create.py
"""A whole Vast rental creates a volume, proves which it is and attaches it."""

import json
from typing import TYPE_CHECKING

import pytest
from state_fixtures import viewed
from vast_rental_wire_support import NEW, answer
from vast_volume_create_support import FRESH, attempts, rig_of, sent
from vast_volume_create_wire import LOST, MADE, ONE, VOLUMES

from compute_ops.core.rent_delivery_types import Status as Delivered
from compute_ops.core.rent_types import Status
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from pathlib import Path

CREATES = [("PUT", VOLUMES), ("PUT", "/api/v0/asks/77/")]
NAMELESS: dict[str, object] = {"id": 9, "machine_id": 20, "instances": []}
WAYS: dict[str, dict[str, object]] = {
    "confirmed": {},
    "lost": {"volume_reply": LOST},
    "no name in the reply": {"volume_reply": answer({"success": True})},
    "lost beside an unnamed one": {"volume_reply": LOST, "others": [NAMELESS]},
}


@pytest.mark.parametrize("way", WAYS.values(), ids=WAYS)
def test_the_new_volume_is_identified_attached_and_mounted(
    tmp_path: Path, way: dict[str, object]
) -> None:
    rig, wire = rig_of(tmp_path)
    vars(wire).update(way)
    result = rig.rent(FRESH)
    assert result.status is Status.RENTED
    assert sent(wire) == CREATES
    volume_put, instance_put = wire.sent("PUT")
    order = json.loads(volume_put.body or b"{}")
    assert order == {"id": 333, "size": 128, "name": order["name"]}
    attached = json.loads(instance_put.body or b"{}")["volume_info"]
    assert (attached["volume_id"], attached["mount_path"]) == (MADE, "/data")
    done = result.delivery
    assert done is not None
    assert done.status is Delivered.READY
    assert done.volume is not None
    assert done.volume.target.identity == ResourceId("vast", str(MADE))
    assert attempts(rig) == [
        ("volume", "confirmed", str(MADE)),
        ("instance", "confirmed", str(NEW)),
    ]


@pytest.mark.parametrize("size", [120, 128])
def test_a_different_listed_size_is_warned_about_and_not_saved(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], size: int
) -> None:
    rig, wire = rig_of(tmp_path)
    wire.changes = {"disk_space": float(size)}
    assert rig.rent(FRESH).status is Status.RENTED
    said = "listed with 120 GiB, not the 128 GiB bought"
    assert (said in capsys.readouterr().err) is (size != 128)
    with viewed(rig.access.root) as db:
        row = db.execute("SELECT requested_gb, machine_id FROM volume_terms").fetchone()
    assert tuple(row) == (128, 20)


def test_a_failed_instance_takes_the_new_volume_with_it(tmp_path: Path) -> None:
    rig, wire = rig_of(tmp_path)
    wire.exited = True
    done = rig.rent(FRESH).delivery
    assert done is not None
    assert done.status is Delivered.FAILED
    assert sent(wire) == [*CREATES, ("DELETE", ONE), ("DELETE", VOLUMES)]


def test_a_new_volume_which_no_longer_fits_is_deleted_without_an_instance(
    tmp_path: Path,
) -> None:
    rig, wire = rig_of(tmp_path)
    wire.moved_to = 21  # only after the volume was confirmed on machine 20
    done = rig.rent(FRESH).delivery
    assert done is not None
    assert done.status is Delivered.FAILED
    assert "volume vast:55 does not fit this instance offer" in done.detail
    assert attempts(rig) == [("volume", "confirmed", str(MADE))]
    assert sent(wire) == [("PUT", VOLUMES), ("DELETE", VOLUMES)]
