#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_vast_rental_existing_volume.py
"""A whole Vast rental attaches a volume already owned and never deletes it."""

import json
from typing import TYPE_CHECKING

from vast_rental_wire_support import NEW
from vast_volume_create_support import REUSE, attempts, reuse_rig, sent
from vast_volume_create_wire import MADE, ONE
from vast_volume_readiness_support import GuestSsh

from compute_ops.core.rent_delivery_types import Status as Delivered
from compute_ops.core.rent_types import Status

if TYPE_CHECKING:
    from pathlib import Path

CREATE = ("PUT", "/api/v0/asks/77/")


def test_a_free_existing_volume_is_attached_without_a_volume_create(
    tmp_path: Path,
) -> None:
    rig, wire = reuse_rig(tmp_path)
    result = rig.rent(REUSE)
    assert result.status is Status.RENTED
    assert sent(wire) == [CREATE]
    (instance_put,) = wire.sent("PUT")
    attached = json.loads(instance_put.body or b"{}")["volume_info"]
    assert attached == {"create_new": False, "volume_id": MADE, "mount_path": "/data"}
    assert attempts(rig) == [("instance", "confirmed", str(NEW))]


def test_a_failed_startup_never_deletes_the_existing_volume(tmp_path: Path) -> None:
    rig, wire = reuse_rig(tmp_path)
    wire.exited = True
    done = rig.rent(REUSE).delivery
    assert done is not None
    assert done.status is Delivered.FAILED
    assert sent(wire) == [CREATE, ("DELETE", ONE)]
    assert wire.row is not None


def test_another_listed_user_fails_the_rental_before_the_guest_is_read(
    tmp_path: Path,
) -> None:
    rig, wire = reuse_rig(tmp_path)
    wire.sharers = [5]
    done = rig.rent(REUSE).delivery
    assert done is not None
    assert done.status is Delivered.FAILED
    assert "volume vast:55 is also listed as used by vast:5" in done.detail
    assert done.blacklist_note == ""
    assert "nor that instance is touched" in done.detail
    assert sent(wire) == [CREATE, ("DELETE", ONE)]
    assert not [r for r in wire.requests if "/instances/5/" in r.url]
    assert isinstance(rig.ssh, GuestSsh)
    assert rig.ssh.mount_reads() == 0
