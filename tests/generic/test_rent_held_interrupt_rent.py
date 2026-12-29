#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_held_interrupt_rent.py
"""After a press no retry is offered."""

from dataclasses import replace
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest
from creation_support import status_of
from fake_waiting import instant_waiting
from held_interrupt_ports import pressing
from held_interrupt_support import BOTH, Steps
from rent_lifecycle_support import Voices, rent_at
from test_rent_retry_lifecycle import lost_instance_site, sessions

from compute_ops.core.rent_delivery_types import Status
from compute_ops.core.rent_stop import settle
from compute_ops.core.retry_quit_choice import Disposition
from compute_ops.core.state.attempts import AttemptStatus

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.rent_types import RentPorts, RentRequest

pytest_plugins = ("sigint_fixtures",)
pytestmark = pytest.mark.usefixtures("default_sigint")

NO_RETRY = "No retry is offered, because Ctrl-C was pressed."


def test_a_held_press_ends_the_rent_without_a_retry_question(tmp_path: Path) -> None:
    site = lost_instance_site(tmp_path)
    port = site.port = pressing(Steps({"delete volume": 1}))
    voices = Voices(site.bound.root, {"retry": "retry"})
    result = rent_at(site, voices, sessions=sessions(site))
    assert result.outcome is not None
    assert result.outcome.disposition is Disposition.UNRESOLVED
    assert [who for who, _ in voices.asked if who == "retry"] == []
    assert NO_RETRY in result.detail
    assert port.sends == BOTH[1:]
    assert (len(site.instance_orders), len(site.volume_orders)) == (1, 1)
    sent = site.instance_orders[0].attempt.attempt_id
    assert status_of(site.bound, sent) is AttemptStatus.UNCLEAR


def test_an_interrupted_delivery_with_a_ticket_is_not_asked_either(
    tmp_path: Path,
) -> None:
    site = lost_instance_site(tmp_path)
    voices = Voices(site.bound.root, {"retry": "wait"})
    resolve = sessions(site)
    first = rent_at(site, voices, sessions=resolve)
    assert first.delivery is not None
    asked = list(voices.asked)
    ports = cast("RentPorts", SimpleNamespace(sessions=resolve))
    waiting = instant_waiting(site.clock)
    request = cast("RentRequest", SimpleNamespace(waiting=waiting))
    args = (site.access, request, ports, voices.askers(advance=True))
    stopped = replace(first.delivery, status=Status.INTERRUPTED)
    said = settle(args, stopped).detail
    assert voices.asked == asked
    assert NO_RETRY in said
