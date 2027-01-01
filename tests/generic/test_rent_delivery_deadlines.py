#!/usr/bin/env python3
# Check the startup and mount stages are timed apart and failure keeps cleanup.
"""SSH and the pin at 590 s and the volume 30 s later, on fake time, for both kinds."""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

import pytest
from destroy_resume_support import KindPort
from readiness_fakes import INSTANCE, VOLUME, World
from rent_delivery_support import FRESH, MOUNT, Site, plan_of
from rental_selection_support import POLICY
from test_rent_delivery import go

from compute_ops.core.deletion_port import Sent
from compute_ops.core.rent_delivery_types import Status
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.rental import MountLevel

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.rental_selection_types import RentalSelection
    from compute_ops.providers.base import provider_inventory as pi
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_observation import LookupResult

EXISTING = replace(
    FRESH,
    policy=replace(POLICY, attachment=replace(MOUNT, existing=VOLUME)),
    new_volume_gb=None,
)


@dataclass
class LateAttachment(World):
    """The volume lists the instance only from a given moment of fake time."""

    attached_from: float = 0.0

    def find_volume(
        self, ref: ResourceId, timeout: float
    ) -> LookupResult[pi.VolumeInfo]:
        """List the rented instance once the moment has come."""
        self.attached = (INSTANCE,) if self.clock.now >= self.attached_from else ()
        return World.find_volume(self, ref, timeout)


@pytest.mark.parametrize(
    ("asked", "bought"), [(FRESH, 1), (EXISTING, 0)], ids=["new", "existing"]
)
def test_a_late_pin_does_not_take_time_from_the_volume_checks(
    tmp_path: Path, asked: RentalSelection, bought: int
) -> None:
    world = LateAttachment(stall=590.0, attached_from=1620.0)
    site = Site(parent=tmp_path, port=None, world=world)
    done = go(site, plan_of(site, asked))
    assert done.status is Status.READY
    assert (done.readiness and done.readiness.achieved) is MountLevel.EXACT
    assert len(site.volume_orders) == bought
    assert site.instance_orders[0].volume == VOLUME
    assert (world.waits, world.clock.now) == ([600], 1620.0)
    assert world.timeouts == [120.0, 110.0, 100.0, 90.0]


def test_a_timed_out_mount_stage_is_named_and_keeps_the_whole_cleanup_budget(
    tmp_path: Path,
) -> None:
    port = KindPort([Presence.LIVE], [Sent(Reply.UNKNOWN)] * 3)
    world = World(stall=590.0, attached=())
    site = Site(parent=tmp_path, port=port, world=world)
    done = go(site, plan_of(site))
    assert done.status is Status.FAILED
    assert world.clock.now == 1000.0 + 590 + 120
    assert "AttachmentNotVerifiedError" in done.detail
    assert "InstanceNeverReadyError" not in done.detail
    assert port.sends == [("instance", "4242")] * 3
    assert site.clock.slept == [30, 30]
    assert "destroy-instance vast:4242" in done.detail
