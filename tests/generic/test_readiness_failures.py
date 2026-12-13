"""Tests for how a readiness wait treats what vast.ai reports, and when it ends."""

import json
from pathlib import Path

import pytest
from fake_client import scripted_client
from fake_ssh import ScriptedSsh, key_changed, ready, refused, target, unreachable
from fake_terminal import FakeTerminal
from fake_transport import ScriptedTransport, ok
from fake_waiting import FakeClock, instant_waiting

from vast_engine.instance_access import Access
from vast_engine.instance_states import InstanceAbsentError
from vast_engine.progress_preference import ProgressPreference
from vast_engine.readiness import wait_until_ready
from vast_engine.ssh_errors import (
    HostKeyChangedError,
    InstanceNeverReadyError,
    SshAuthenticationError,
)
from vast_engine.vast_client import VastClient
from vast_engine.waiting import Waiting


def account(state: str = "running", answers: int = 12) -> VastClient:
    """Return a client reporting one instance state, as often as it is asked."""
    body = json.dumps({"instances": {"id": 4242, "actual_status": state}})
    return scripted_client(ScriptedTransport([ok(body) for _ in range(answers)]))


def account_reports(*reports: tuple[str, str], repeats: int = 1) -> VastClient:
    """Return a client reporting each state-and-diary pair, last one held."""
    bodies = [
        ok(
            json.dumps(
                {
                    "instances": {
                        "id": 4242,
                        "actual_status": state,
                        "status_msg": message,
                    }
                }
            )
        )
        for state, message in reports
        for _ in range(repeats)
    ]
    return scripted_client(ScriptedTransport(bodies))


def account_states(*states: str) -> VastClient:
    """Return a client reporting each state once, its diary left empty."""
    return account_reports(*((state, "") for state in states))


def account_gone() -> VastClient:
    """Return a client answering, once, that no such instance exists."""
    return scripted_client(ScriptedTransport([ok('{"instances": null}')]))


def access_to(transport: ScriptedSsh, state_dir: Path) -> Access:
    """Return everything needed to reach the instance in these tests."""
    return Access(transport=transport, target=target(), state_dir=state_dir)


def test_a_dead_looking_state_is_waited_out_to_its_bound(tmp_path: Path) -> None:
    clock = FakeClock()
    transport = ScriptedSsh([unreachable()])
    with pytest.raises(InstanceNeverReadyError, match="Connection refused"):
        wait_until_ready(
            account("offline"),
            access_to(transport, tmp_path),
            instant_waiting(clock),
        )
    assert clock.slept, "the wait must run its course rather than quit early"
    assert len(clock.slept) == 6


def test_every_changed_report_is_narrated_exactly_once(tmp_path: Path) -> None:
    clock = FakeClock()
    terminal = FakeTerminal()
    waiting = Waiting(
        timeout_seconds=30.0,
        interval_seconds=10.0,
        progress=ProgressPreference(stream=terminal),
        clock=clock.read,
        sleep=clock.sleep,
    )
    transport = ScriptedSsh([unreachable()])
    with pytest.raises(InstanceNeverReadyError):
        wait_until_ready(
            account_reports(
                ("creating", "5c32499a: Pulling fs layer"),
                ("offline", "5c32499a: Pulling fs layer"),
                ("offline", "5c32499a: Pulling fs layer"),
            ),
            access_to(transport, tmp_path),
            waiting,
        )
    drawn = terminal.getvalue()
    assert "[00:00 / 00:30] creating > 5c32499a: Pulling fs layer" in drawn
    assert "[00:10 / 00:30] offline > 5c32499a: Pulling fs layer" in drawn
    assert drawn.count("offline >") == 1


def test_an_unchanged_report_prints_no_new_line(tmp_path: Path) -> None:
    clock = FakeClock()
    terminal = FakeTerminal()
    waiting = Waiting(
        timeout_seconds=30.0,
        interval_seconds=10.0,
        progress=ProgressPreference(stream=terminal),
        clock=clock.read,
        sleep=clock.sleep,
    )
    transport = ScriptedSsh([unreachable()])
    with pytest.raises(InstanceNeverReadyError):
        wait_until_ready(
            account("running", answers=3),
            access_to(transport, tmp_path),
            waiting,
        )
    assert terminal.getvalue().count("running >") == 1
    assert "no change" not in terminal.getvalue()


def test_narration_pairs_the_state_with_its_diary_line(tmp_path: Path) -> None:
    clock = FakeClock()
    terminal = FakeTerminal()
    waiting = Waiting(
        timeout_seconds=10.0,
        interval_seconds=10.0,
        progress=ProgressPreference(stream=terminal),
        clock=clock.read,
        sleep=clock.sleep,
    )
    transport = ScriptedSsh([unreachable()])
    with pytest.raises(InstanceNeverReadyError):
        wait_until_ready(
            account_reports(("offline", "5c32499a: Pulling fs layer")),
            access_to(transport, tmp_path),
            waiting,
        )
    assert "[00:00 / 00:10] offline > 5c32499a: Pulling fs layer" in terminal.getvalue()


def test_a_stale_report_heartbeats_after_a_minute(tmp_path: Path) -> None:
    clock = FakeClock()
    terminal = FakeTerminal()
    waiting = Waiting(
        timeout_seconds=70.0,
        interval_seconds=10.0,
        progress=ProgressPreference(stream=terminal),
        clock=clock.read,
        sleep=clock.sleep,
    )
    transport = ScriptedSsh([unreachable()])
    with pytest.raises(InstanceNeverReadyError):
        wait_until_ready(
            account("running", answers=7),
            access_to(transport, tmp_path),
            waiting,
        )
    drawn = terminal.getvalue()
    assert drawn.count("running >") == 1
    assert "[01:00 / 01:10] no change" in drawn
    assert drawn.count("no change") == 1


def test_an_instance_that_vanished_ends_the_wait_at_once(tmp_path: Path) -> None:
    clock = FakeClock()
    transport = ScriptedSsh([unreachable()])
    with pytest.raises(InstanceAbsentError, match=r"not on vast\.ai's account"):
        wait_until_ready(
            account_gone(),
            access_to(transport, tmp_path),
            instant_waiting(clock),
        )
    assert clock.slept == []


def test_a_refused_key_is_not_something_to_keep_waiting_for(tmp_path: Path) -> None:
    clock = FakeClock()
    transport = ScriptedSsh([refused()])
    with pytest.raises(SshAuthenticationError) as raised:
        wait_until_ready(
            account(),
            access_to(transport, tmp_path),
            instant_waiting(clock),
        )
    assert "no other key is tried" in str(raised.value)
    assert clock.slept == []


def test_a_refusal_while_still_booting_is_waited_out(tmp_path: Path) -> None:
    clock = FakeClock()
    transport = ScriptedSsh([refused(), ready()])
    fingerprint = wait_until_ready(
        account_states("creating", "running"),
        access_to(transport, tmp_path),
        instant_waiting(clock),
    )
    assert fingerprint == "SHA256:first"


def test_a_refusal_that_outlasts_boot_still_ends_the_wait(tmp_path: Path) -> None:
    clock = FakeClock()
    transport = ScriptedSsh([refused(), refused()])
    with pytest.raises(SshAuthenticationError) as raised:
        wait_until_ready(
            account_states("creating", "running"),
            access_to(transport, tmp_path),
            instant_waiting(clock),
        )
    assert "no other key is tried" in str(raised.value)


def test_a_host_key_ssh_itself_rejects_stops_the_wait(tmp_path: Path) -> None:
    clock = FakeClock()
    transport = ScriptedSsh([key_changed()])
    with pytest.raises(HostKeyChangedError):
        wait_until_ready(
            account(),
            access_to(transport, tmp_path),
            instant_waiting(clock),
        )
