#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_held_interrupt_resume.py
"""What a second press stopped, a later rent takes up without a second delete."""

from typing import TYPE_CHECKING

import pytest
from fake_waiting import FakeClock
from held_interrupt_ports import Checked, Pressing, pressing
from held_interrupt_rig import mismatch
from held_interrupt_support import BOTH, Steps
from rent_delivery_support import Site
from rent_lifecycle_support import Voices, rent_at, rows

from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

pytest_plugins = ("sigint_fixtures",)
pytestmark = pytest.mark.usefixtures("default_sigint")


class Waited(FakeClock):
    """A clock which reaches the listing wait once a delete has been sent."""

    port: Pressing

    def sleep(self, seconds: float) -> None:
        """Reach the step, then pass the time."""
        if self.port.sends:
            self.port.steps.reached("listing wait")
        super().sleep(seconds)


@pytest.mark.parametrize("step", ["account check", "delete instance"])
def test_a_later_rent_finishes_what_a_second_press_stopped(
    tmp_path: Path, step: str
) -> None:
    steps = Steps({step: 2})
    port, market = pressing(steps), Checked()
    site = Site(parent=tmp_path, port=port, market=market, world=mismatch())
    market.steps, market.orders = steps, site.instance_orders
    with pytest.raises(KeyboardInterrupt):
        rent_at(site, Voices(site.access.root))
    assert port.sends == []
    rent_at(site, Voices(site.access.root, {"consent": "no"}), advance=False)
    assert port.sends == BOTH
    assert len(site.instance_orders) == 1


def test_after_an_acknowledged_delete_a_later_rent_sends_no_second_one(
    tmp_path: Path,
) -> None:
    steps = Steps({"listing wait": 2})
    clock = Waited()
    clock.port = pressing(steps)
    site = Site(parent=tmp_path, port=clock.port, world=mismatch(), clock=clock)
    with pytest.raises(KeyboardInterrupt):
        rent_at(site, Voices(site.access.root))
    assert clock.port.sends == BOTH[:1]
    with pytest.raises(StateError, match="run the rental again"):
        rent_at(site, Voices(site.access.root))
    assert clock.port.sends == BOTH[:1]
    rent_at(site, Voices(site.access.root, {"consent": "no"}), advance=False)
    assert clock.port.sends == BOTH
    assert (len(site.instance_orders), len(site.volume_orders)) == (1, 1)
    assert rows(site.access.root, "SELECT native_id FROM resource") == []
