"""Tests for waiting until an instance genuinely answers over SSH."""

from typing import TYPE_CHECKING

import pytest
from fake_client import scripted_client
from fake_ssh import ScriptedSsh, ready, unreachable
from fake_transport import ScriptedTransport, ok
from fake_waiting import FakeClock, instant_waiting
from readiness_support import access_to, account
from unheeded_support import unheeded

from compute_ops.core.ssh_errors import InstanceNeverReadyError
from compute_ops.providers.vast.readiness import wait_until_ready

if TYPE_CHECKING:
    from compute_ops.core.ssh_transport import Probe
    from compute_ops.providers.base.ssh_target import SshTarget
    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse


class Slow(ScriptedSsh):
    """An instance whose every connection attempt takes a fixed time."""

    def __init__(self, clock: FakeClock, seconds: float) -> None:
        """Answer ready, but only after spending ``seconds`` of the clock."""
        super().__init__([ready()])
        self.clock, self.seconds = clock, seconds

    def probe(self, target: SshTarget) -> Probe:
        """Spend the time, then answer."""
        self.clock.now += self.seconds
        return super().probe(target)


class SlowStatus(ScriptedTransport):
    """A provider whose one status answer takes a fixed time to arrive."""

    def __init__(self, clock: FakeClock, seconds: float) -> None:
        """Answer running, but only after spending ``seconds`` of the clock."""
        body = '{"instances": {"id": 4242, "actual_status": "running"}}'
        super().__init__([ok(body)])
        self.clock, self.seconds = clock, seconds

    def send(self, request: HttpRequest) -> HttpResponse:
        """Spend the time, then answer."""
        self.clock.now += self.seconds
        return super().send(request)


@pytest.mark.parametrize(
    ("probes", "slept"),
    [([ready()], []), ([unreachable(), unreachable(), ready()], [10.0, 10.0])],
)
def test_an_instance_is_waited_for_only_until_it_answers(
    probes: list[Probe], slept: list[float]
) -> None:
    clock = FakeClock()
    transport = ScriptedSsh(probes)
    wait_until_ready(account(), access_to(transport), instant_waiting(clock), unheeded)
    assert clock.slept == slept


def test_an_instance_that_never_answers_gives_up_saying_what_it_saw() -> None:
    clock = FakeClock()
    transport = ScriptedSsh([unreachable()])
    waiting = instant_waiting(clock, timeout=30.0)
    with pytest.raises(InstanceNeverReadyError) as raised:
        wait_until_ready(account(), access_to(transport), waiting, unheeded)
    assert "Connection refused" in str(raised.value)
    assert "left running" not in str(raised.value)
    assert "vast:4242" in str(raised.value)


def test_the_wait_never_runs_past_its_bound() -> None:
    clock = FakeClock()
    transport = ScriptedSsh([unreachable()])
    waiting = instant_waiting(clock, timeout=25.0)
    with pytest.raises(InstanceNeverReadyError):
        wait_until_ready(account(), access_to(transport), waiting, unheeded)
    assert clock.slept == [10.0, 10.0, 5.0]
    assert clock.now == 1025.0


@pytest.mark.parametrize("slow_ssh", [False, True])
def test_a_slow_answer_after_the_bound_is_never_acted_on(*, slow_ssh: bool) -> None:
    clock = FakeClock()
    status = account() if slow_ssh else scripted_client(SlowStatus(clock, 40.0))
    ssh = Slow(clock, 40.0) if slow_ssh else ScriptedSsh()
    with pytest.raises(InstanceNeverReadyError) as raised:
        wait_until_ready(
            status, access_to(ssh), instant_waiting(clock, timeout=30.0), unheeded
        )
    assert ("only after the deadline" in str(raised.value)) is slow_ssh
