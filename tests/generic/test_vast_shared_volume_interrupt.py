#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_vast_shared_volume_interrupt.py
"""A Ctrl-C while the shared volume is recorded offers no machine to avoid."""

import sys
from dataclasses import replace
from typing import TYPE_CHECKING

from vast_volume_create_support import FRESH, rig_of, sent
from vast_volume_create_wire import ONE, VOLUMES
from vast_volume_readiness_support import GuestSsh

from compute_ops.core.rent_delivery_types import Status as Delivered
from compute_ops.core.volume_shared import VolumeSharedError

if TYPE_CHECKING:
    from pathlib import Path

CREATES = [("PUT", VOLUMES), ("PUT", "/api/v0/asks/77/")]


def test_a_ctrl_c_while_keeping_a_shared_volume_offers_no_blacklisting(
    tmp_path: Path,
) -> None:
    rig, wire = rig_of(tmp_path)
    wire.sharers = [5]
    clock = rig.access.clock
    landed: list[list[tuple[str, str]]] = []

    def interrupted() -> int:
        # The first reading while the shared failure is handled saves the record.
        if not landed and isinstance(sys.exception(), VolumeSharedError):
            landed.append(sent(wire))
            raise KeyboardInterrupt
        return clock()

    rig.access = replace(rig.access, clock=interrupted)
    done = rig.rent(FRESH).delivery
    assert landed == [CREATES]
    assert isinstance(rig.ssh, GuestSsh)
    assert rig.ssh.mount_reads() == 0
    assert done is not None
    assert done.status is Delivered.INTERRUPTED
    assert sent(wire) == [*CREATES, ("DELETE", ONE)]
    assert done.volume_shared
    assert done.blacklist_note == ""
