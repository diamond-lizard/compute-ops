#!/usr/bin/env python3
# Check which outcomes end the readiness wait early.
"""Tests for the outcomes that end a readiness wait before its bound."""

from typing import TYPE_CHECKING

import pytest
from fake_ssh import ScriptedSsh, key_changed, ready, refused, unreachable
from fake_waiting import FakeClock, instant_waiting
from readiness_support import access_to, account, account_gone, account_states
from unheeded_support import unheeded

from compute_ops.core.ssh_errors import (
    HostKeyChangedError,
    InstanceNeverReadyError,
    SshAuthenticationError,
)
from compute_ops.providers.vast.instance_states import InstanceAbsentError
from compute_ops.providers.vast.readiness import wait_until_ready

if TYPE_CHECKING:
    from compute_ops.core.ssh_transport import Probe


def wait(
    clock: FakeClock, states: list[str], probes: list[Probe], timeout: float = 1200.0
) -> None:
    """Wait on an instance reporting ``states``, the last held, and probed as told."""
    reports = states + states[-1:] * (130 - len(states))
    ssh = access_to(ScriptedSsh(probes))
    waiting = instant_waiting(clock, timeout)
    wait_until_ready(account_states(*reports), ssh, waiting, unheeded)


@pytest.mark.parametrize("refusals", [1, 60])
def test_a_refusal_that_ends_within_the_period_is_waited_out(refusals: int) -> None:
    clock = FakeClock()
    wait(clock, ["running"], [refused()] * refusals + [ready()])
    assert clock.slept == [10.0] * refusals


@pytest.mark.parametrize(
    "probes",
    [[refused()], [refused(), *[unreachable()] * 59, refused()]],
)
def test_a_refusal_that_outlasts_the_period_ends_the_wait(probes: list[Probe]) -> None:
    clock = FakeClock()
    with pytest.raises(SshAuthenticationError) as raised:
        wait(clock, ["running"], probes)
    assert "no other key is tried" in str(raised.value)
    assert clock.slept == [10.0] * 60


def test_refusals_before_running_do_not_start_the_period() -> None:
    clock = FakeClock()
    with pytest.raises(SshAuthenticationError):
        wait(clock, ["creating"] * 15 + ["running"], [refused()])
    assert clock.slept == [10.0] * 75


def test_the_period_starts_at_a_refusal_not_at_running() -> None:
    clock = FakeClock()
    wait(clock, ["running"], [*[unreachable()] * 70, refused(), ready()])
    assert clock.slept == [10.0] * 71


def test_the_startup_limit_wins_when_it_comes_first() -> None:
    clock = FakeClock()
    with pytest.raises(InstanceNeverReadyError, match="Permission denied"):
        wait(clock, ["running"], [refused()], 600.0)
    assert clock.slept == [10.0] * 60


def test_a_changed_key_right_after_running_ends_the_wait_at_once() -> None:
    clock = FakeClock()
    with pytest.raises(HostKeyChangedError):
        wait(clock, ["running"], [refused(), key_changed()])
    assert clock.slept == [10.0]


def test_a_host_key_ssh_itself_rejects_stops_the_wait() -> None:
    clock = FakeClock()
    transport = ScriptedSsh([key_changed()])
    with pytest.raises(HostKeyChangedError) as raised:
        wait_until_ready(
            account(), access_to(transport), instant_waiting(clock), unheeded
        )
    assert raised.value.instance.native_id == "4242"
    assert "vast:4242" in str(raised.value)


def test_an_instance_that_vanished_ends_the_wait_at_once() -> None:
    clock = FakeClock()
    transport = ScriptedSsh([unreachable()])
    with pytest.raises(InstanceAbsentError, match=r"not on vast\.ai's account"):
        wait_until_ready(
            account_gone(), access_to(transport), instant_waiting(clock), unheeded
        )
    assert clock.slept == []
