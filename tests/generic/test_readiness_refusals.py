#!/usr/bin/env python3
# Check which outcomes end the readiness wait early.
"""Tests for the outcomes that end a readiness wait before its bound."""

import pytest
from fake_ssh import ScriptedSsh, key_changed, ready, refused, unreachable
from fake_waiting import FakeClock, instant_waiting
from readiness_support import access_to, account, account_gone, account_states
from unheeded_support import unheeded

from compute_ops.core.ssh_errors import HostKeyChangedError, SshAuthenticationError
from compute_ops.providers.vast.instance_states import InstanceAbsentError
from compute_ops.providers.vast.readiness import wait_until_ready


def test_a_refused_key_is_not_something_to_keep_waiting_for() -> None:
    clock = FakeClock()
    transport = ScriptedSsh([refused()])
    with pytest.raises(SshAuthenticationError) as raised:
        wait_until_ready(
            account(), access_to(transport), instant_waiting(clock), unheeded
        )
    assert "no other key is tried" in str(raised.value)
    assert clock.slept == []


def test_a_refusal_while_still_booting_is_waited_out() -> None:
    clock = FakeClock()
    transport = ScriptedSsh([refused(), ready()])
    wait_until_ready(
        account_states("creating", "running"),
        access_to(transport),
        instant_waiting(clock),
        unheeded,
    )
    assert clock.slept == [10.0]


def test_a_refusal_that_outlasts_boot_still_ends_the_wait() -> None:
    clock = FakeClock()
    transport = ScriptedSsh([refused(), refused()])
    with pytest.raises(SshAuthenticationError) as raised:
        wait_until_ready(
            account_states("creating", "running"),
            access_to(transport),
            instant_waiting(clock),
            unheeded,
        )
    assert "no other key is tried" in str(raised.value)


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
