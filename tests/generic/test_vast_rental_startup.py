#!/usr/bin/env python3
# Check a Vast rental waits for its endpoint only inside the one readiness budget.
"""Scripted HTTP and fake time; the rental polls a loading endpoint until exact."""

from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from fake_waiting import FakeClock
from state_fixtures import viewed
from vast_rental_adapter_support import Rig
from vast_rental_wire_support import NEW, Wire, answer

from compute_ops.core.rent_delivery_types import Status
from compute_ops.core.state.pins import host_key, pending_pin

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

ONE = f"/api/v0/instances/{NEW}/"


class Loading(Wire):
    """Vast whose new instance hides its endpoint from its first ``polls`` reads."""

    def __init__(self, polls: int, clock: FakeClock | None = None) -> None:
        """Hide the endpoint for ``polls`` reads; ``clock`` stalls the second read."""
        super().__init__()
        self.polls, self.hidden, self.reads, self.clock = polls, 0, 0, clock
        self.full: dict[str, object] | None = None

    def _read(self) -> bool:
        """Count one read of the instance; the second stalls the clock."""
        self.reads += 1
        if self.clock and self.reads == 2:
            self.clock.now += 700.0
        hide = self.hidden < self.polls
        self.hidden += hide
        return hide

    def send(self, request: HttpRequest) -> HttpResponse:
        """Hide, then show, the endpoint; a destroy removes the instance."""
        route = (request.method, urlsplit(request.url).path)
        if route == ("DELETE", ONE):
            self.requests.append(request)
            self.record = None
            return answer({"success": True})
        if route == ("GET", ONE) and self.record is not None:
            self.full = self.full or self.record
            hide = self._read()
            kept = {k: v for k, v in self.full.items() if not hide or "ssh" not in k}
            self.record = kept
        return super().send(request)


def test_a_loading_endpoint_is_polled_until_it_is_exact(tmp_path: Path) -> None:
    wire, seen = Loading(2), []
    rig = Rig(tmp_path, wire=wire)
    rig.ssh.during = lambda: seen.append(wire.hidden)
    done = rig.rent().delivery
    assert done is not None
    assert (done.status, wire.hidden, set(seen)) == (Status.READY, 2, {2})


def test_an_endpoint_never_shown_sends_no_ssh_and_is_cleaned_up(tmp_path: Path) -> None:
    wire = Loading(10**9)
    rig = Rig(tmp_path, wire=wire)
    done = rig.rent().delivery
    assert done is not None
    assert (done.status, rig.ssh.commands) == (Status.FAILED, [])
    assert len(wire.sent("DELETE")) == 1
    with viewed(rig.access.root) as db:
        assert (host_key(db, 1), pending_pin(db, 1)) == (None, None)


def test_a_slow_endpoint_check_leaves_startup_no_budget_for_ssh(tmp_path: Path) -> None:
    clock = FakeClock()
    wire = Loading(0, clock)
    rig = Rig(tmp_path, wire=wire, clock=clock)
    done = rig.rent().delivery
    assert done is not None
    assert (done.status, rig.ssh.commands) == (Status.FAILED, [])
    assert len(wire.sent("DELETE")) == 1
