#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_accrual_consent.py
"""Time passing at the question keeps consent; a moved rate or target does not."""

import io
from dataclasses import replace
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from fake_terminal import FakeTerminal, unexpected_prompt
from fake_waiting import instant_waiting
from readiness_fakes import INSTANCE, VOLUME
from rent_delivery_support import FRESH, ports_of
from rent_preview_support import Scene
from rental_later_recovery_support import lines
from test_rent_exposure_integration import survivor_site

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.destroy_resume_results import Resolved
from compute_ops.core.rent import rent
from compute_ops.core.rent_types import Askers, RentPorts, RentRequest, Status
from compute_ops.core.rental_recovery_ports import Adapter, Ports
from compute_ops.core.retry_quit_choice import Terminal
from compute_ops.core.state.deletion_types import Presence

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

MONTH_S = 30 * 24 * 3600
CHANGES: dict[str, tuple[Callable[[Scene], object], Status]] = {
    "time only": (lambda _: None, Status.RENTED),
    "rate": (lambda s: setattr(s, "price", Decimal("0.6")), Status.STALE),
    "target": (
        lambda s: s.port.seen.__setitem__(0, Presence.UNKNOWN),
        Status.STALE,
    ),
}


@pytest.mark.parametrize(("change", "ending"), CHANGES.values(), ids=CHANGES)
def test_only_a_changed_rate_or_target_outdates_acknowledged_charges(
    tmp_path: Path, change: Callable[[Scene], object], ending: Status
) -> None:
    site = survivor_site(tmp_path, [VOLUME], [INSTANCE])
    ticks, passed, asked = site.access.clock, [0], list[str]()
    site.access = replace(site.access, clock=lambda: ticks() + passed[0])
    account, port = site.bound.account, site.port
    assert port is not None
    scene = Scene(site.access, account, site.market, site, port, site.lookup)
    adapter = Adapter(Resolved(port, account), site.lookup)
    recovery = Ports(lambda _: adapter, lines, lambda _: None)
    preflight = replace(scene.preflight(), recovery=recovery)

    def charges(_: str) -> str:
        asked.append("charges")
        return "yes"

    def consent(_: str) -> str:
        asked.append("consent")
        site.clock.now += MONTH_S
        passed[0] = MONTH_S * 1_000_000
        change(scene)
        return "yes"

    said = Confirmation(ask=consent, output=io.StringIO(), input_stream=FakeTerminal())
    money = Terminal(charges, io.StringIO(), FakeTerminal())
    again = Terminal(unexpected_prompt, None, FakeTerminal())
    ports = RentPorts(preflight, ports_of(site), lambda _: None)
    request = RentRequest(FRESH, instant_waiting(site.clock), 1)
    result = rent(site.access, request, ports, Askers(said, money, again))
    assert (result.status, asked) == (ending, ["charges", "consent"])
    sends = 1 if ending is Status.RENTED else 0
    assert (len(site.volume_orders), len(site.instance_orders)) == (sends, sends)
    if ending is Status.STALE:
        why = "outstanding charges or local state changed since the preview"
        assert result.detail.startswith(why)
