#!/usr/bin/env python3
# Imported by the held Ctrl-C tests: a delivery site whose steps are noted.
"""The account check, each delete and the listing wait can press Ctrl-C."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from held_interrupt_ports import Checked, Pressing, pressing
from held_interrupt_support import Steps
from readiness_fakes import INSTANCE, World
from rent_delivery_support import Site, plan_of, ports_of
from test_rent_delivery import go

from compute_ops.providers.base.provider_mount_identity import IdentityResult

if TYPE_CHECKING:
    from pathlib import Path

    from rent_delivery_support import Answer

    from compute_ops.core.rent_delivery_types import Delivery, DeliveryPorts


def mismatch() -> World:
    """Return a world whose volume is not the one mounted, so that a rental fails."""
    return World(identity=IdentityResult.MISMATCH)


def rigged(
    parent: Path,
    presses: dict[str, int],
    *,
    world: World | None = None,
    instances: list[Answer] | None = None,
) -> tuple[Site, DeliveryPorts, Steps, Pressing]:
    """Wire a site whose account check, deletes and listing wait press Ctrl-C.

    ``world`` and ``instances`` are given here, as the ports bind them at once.
    """
    steps = Steps(presses)
    port, market = pressing(steps), Checked()
    site = Site(
        parent=parent,
        port=port,
        market=market,
        world=world or World(),
        instances=instances or [INSTANCE],
    )
    market.steps, market.orders = steps, site.instance_orders
    ports = ports_of(site)
    waiting = ports.waiting

    def sleep(seconds: float) -> None:
        if port.sends:
            steps.reached("listing wait")
        waiting.sleep(seconds)

    slowed = replace(waiting, sleep=sleep)
    return site, replace(ports, waiting=slowed, notice=steps.seen.append), steps, port


def delivered(site: Site, ports: DeliveryPorts) -> Delivery:
    """Deliver; a KeyboardInterrupt fails the test and does not stop the runner."""
    try:
        return go(site, plan_of(site), ports)
    except KeyboardInterrupt:
        pytest.fail("Ctrl-C stopped the cleanup")
