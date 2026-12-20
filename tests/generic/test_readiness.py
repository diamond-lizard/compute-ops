"""Tests for waiting until an instance genuinely answers over SSH."""

import pytest
from fake_ssh import ScriptedSsh, ready, unreachable
from fake_waiting import FakeClock, instant_waiting
from readiness_support import access_to, account

from compute_ops.core.ssh_errors import InstanceNeverReadyError
from compute_ops.providers.vast.readiness import wait_until_ready


def test_an_instance_that_answers_is_waited_for_no_longer() -> None:
    clock = FakeClock()
    transport = ScriptedSsh([ready()])
    wait_until_ready(account(), access_to(transport), instant_waiting(clock))
    assert clock.slept == []


def test_an_instance_still_booting_is_waited_out() -> None:
    clock = FakeClock()
    transport = ScriptedSsh([unreachable(), unreachable(), ready()])
    wait_until_ready(account(), access_to(transport), instant_waiting(clock))
    assert clock.slept == [10.0, 10.0]


def test_an_instance_that_never_answers_gives_up_saying_what_it_saw() -> None:
    clock = FakeClock()
    transport = ScriptedSsh([unreachable()])
    with pytest.raises(InstanceNeverReadyError) as raised:
        wait_until_ready(
            account(),
            access_to(transport),
            instant_waiting(clock, timeout=30.0),
        )
    assert "Connection refused" in str(raised.value)
    assert "left running" in str(raised.value)
    assert "vast:4242" in str(raised.value)
