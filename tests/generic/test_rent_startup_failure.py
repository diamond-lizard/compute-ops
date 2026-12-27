#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_startup_failure.py
"""A rental acts on a failing reply only if it lands before the deadline."""

import json
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

import pytest
from fake_transport import ok
from fake_waiting import FakeClock
from rented_terms_support import ONE, routes
from vast_rental_adapter_support import Rig
from vast_rental_wire_support import Wire

from compute_ops.core.rent_delivery_types import Status

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse


class Exited(Wire):
    """A new instance reported as exited, without endpoint, by a slow reply."""

    def __init__(self, clock: FakeClock, seconds: float, shown: int = 0) -> None:
        """Answer ``shown`` reads as usual, then spend ``seconds`` on each.

        With none shown, the exited reads name no endpoint.
        """
        super().__init__()
        self.clock, self.seconds, self.shown = clock, seconds, shown
        self.unnamed = not shown

    def send(self, request: HttpRequest) -> HttpResponse:
        """Answer a read as exited and let a delete remove the instance."""
        route = (request.method, urlsplit(request.url).path)
        if route == ("DELETE", ONE):
            self.requests.append(request)
            self.record = None
            return ok()
        if route != ("GET", ONE) or self.record is None:
            return super().send(request)
        if self.shown:
            self.shown -= 1
            return super().send(request)
        self.requests.append(request)
        self.clock.now += self.seconds
        record = {
            k: v
            for k, v in self.record.items()
            if not (self.unnamed and k.startswith("ssh_"))
        }
        return ok(json.dumps({"instances": {**record, "actual_status": "exited"}}))


@pytest.mark.parametrize(
    ("seconds", "named"),
    [(0.0, "InstanceStartupFailedError"), (7000.0, "InstanceNeverReadyError")],
    ids=["in-time", "late"],
)
def test_a_late_failing_reply_in_the_endpoint_wait_is_discarded(
    tmp_path: Path, seconds: float, named: str
) -> None:
    clock = FakeClock()
    wire = Exited(clock, seconds)
    rig = Rig(tmp_path, wire=wire, clock=clock)
    done = rig.rent().delivery
    assert done is not None
    assert done.status is Status.FAILED
    assert named in done.detail
    sent = routes(wire)
    before = sent[: sent.index(("DELETE", ONE))]
    # one read by the endpoint wait, then the two of the cleanup before it sends
    assert before.count(("GET", ONE)) == 3
    assert [line for line in rig.ssh.commands if line[0] == "ssh"] == []


@pytest.mark.parametrize(
    ("seconds", "named"),
    [(0.0, "InstanceStartupFailedError"), (7000.0, "InstanceNeverReadyError")],
    ids=["in-time", "late"],
)
def test_a_late_failing_reply_at_the_endpoint_check_is_discarded(
    tmp_path: Path, seconds: float, named: str
) -> None:
    clock = FakeClock()
    wire = Exited(clock, seconds, shown=1)
    done = Rig(tmp_path, wire=wire, clock=clock).rent().delivery
    assert done is not None
    assert done.status is Status.FAILED
    assert named in done.detail
    assert len(wire.sent("DELETE")) == 1
