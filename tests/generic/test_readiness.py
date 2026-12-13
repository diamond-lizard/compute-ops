"""Tests for waiting until an instance genuinely answers over SSH."""

import json
from pathlib import Path

import pytest
from fake_client import scripted_client
from fake_ssh import ScriptedSsh, ready, target, unreachable
from fake_transport import ScriptedTransport, ok
from fake_waiting import FakeClock, instant_waiting

from vast_engine.instance_access import Access
from vast_engine.readiness import wait_until_ready
from vast_engine.ssh_errors import (
    InstanceNeverReadyError,
)
from vast_engine.vast_client import VastClient


def account(state: str = "running", answers: int = 12) -> VastClient:
    """Return a client reporting one instance state, as often as it is asked."""
    body = json.dumps({"instances": {"id": 4242, "actual_status": state}})
    return scripted_client(ScriptedTransport([ok(body) for _ in range(answers)]))


def access_to(transport: ScriptedSsh, state_dir: Path) -> Access:
    """Return everything needed to reach the instance in these tests."""
    return Access(transport=transport, target=target(), state_dir=state_dir)


def test_an_instance_that_answers_is_waited_for_no_longer(tmp_path: Path) -> None:
    clock = FakeClock()
    transport = ScriptedSsh([ready()])
    fingerprint = wait_until_ready(
        account(),
        access_to(transport, tmp_path),
        instant_waiting(clock),
    )
    assert fingerprint == "SHA256:first"
    assert clock.slept == []


def test_an_instance_still_booting_is_waited_out(tmp_path: Path) -> None:
    clock = FakeClock()
    transport = ScriptedSsh([unreachable(), unreachable(), ready()])
    fingerprint = wait_until_ready(
        account(),
        access_to(transport, tmp_path),
        instant_waiting(clock),
    )
    assert fingerprint == "SHA256:first"
    assert clock.slept == [10.0, 10.0]


def test_an_instance_that_never_answers_gives_up_saying_what_it_saw(
    tmp_path: Path,
) -> None:
    clock = FakeClock()
    transport = ScriptedSsh([unreachable()])
    with pytest.raises(InstanceNeverReadyError) as raised:
        wait_until_ready(
            account(),
            access_to(transport, tmp_path),
            instant_waiting(clock, timeout=30.0),
        )
    assert "Connection refused" in str(raised.value)
    assert "left running" in str(raised.value)
