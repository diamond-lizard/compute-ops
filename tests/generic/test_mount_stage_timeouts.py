#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_mount_stage_timeouts.py
"""A timeout after the attachment was verified does not call it unverified."""

from typing import TYPE_CHECKING

import pytest
from readiness_fakes import World, ports_for
from test_rental_readiness import rental

from compute_ops.core.mount_pin import EndpointNotReconfirmedError
from compute_ops.core.rent_delivery_reasons import reason
from compute_ops.core.rental_readiness import ready_rental

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.ssh_target import SshTarget


def test_a_late_second_pin_check_says_the_endpoint_was_not_confirmed_again(
    tmp_path: Path,
) -> None:
    world = World()
    with rental(tmp_path) as (run, instance, target):

        def resolve() -> SshTarget:
            world.clock.now += 200.0 if world.seen else 0.0  # after the mount read
            return target

        with pytest.raises(EndpointNotReconfirmedError) as raised:
            ready_rental(run, instance, lambda _: target, ports_for(world, resolve))
    assert len(world.seen) == 1
    assert reason(raised.value) == (
        "EndpointNotReconfirmedError: the instance did not become ready; volume "
        "mount stage timed out: vast:0011 at /data dir was verified, but the "
        "endpoint of vast:4242 could not be confirmed again within 120s"
    )
