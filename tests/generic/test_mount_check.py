"""Tests for confirming a volume is genuinely mounted before anything uses it."""

from typing import TYPE_CHECKING

import pytest
from fake_ssh import ScriptedSsh, target
from fake_waiting import FakeClock, instant_waiting

from compute_ops.core.command_runner import CommandResult
from compute_ops.core.instance_access import Access
from compute_ops.core.mount_check import (
    VolumeNotMountedError,
    observe_guest_mount,
    wait_until_mounted,
)
from compute_ops.providers.base.provider_observation import Inconclusive

if TYPE_CHECKING:
    from compute_ops.providers.base.ssh_target import SshTarget

ROW = "36 25 8:1 / /my\\040volume rw - ext4 /dev/vdb1 rw\n"
MOUNTED = CommandResult(0, ROW, "")
NOT_MOUNTED = CommandResult(0, "25 1 0:29 / / rw - overlay overlay rw\n", "")
STACKED = CommandResult(0, ROW + ROW.replace("vdb1", "vdc1"), "")
PATH = "/my volume"


class SlowSsh(ScriptedSsh):
    """An instance whose every answer takes 40 seconds to arrive."""

    clock: FakeClock

    def run(self, where: SshTarget, command: str) -> CommandResult:
        """Take 40 seconds, then answer as scripted."""
        self.clock.now += 40.0
        return super().run(where, command)


def access_with(transport: ScriptedSsh) -> Access:
    """Return everything needed to reach the instance in these tests."""
    return Access(transport=transport, target=target())


def test_a_mount_that_appears_later_is_waited_for_and_decoded() -> None:
    clock = FakeClock()
    transport = ScriptedSsh(results=[NOT_MOUNTED, NOT_MOUNTED, MOUNTED])
    mount = wait_until_mounted(access_with(transport), PATH, instant_waiting(clock))
    assert (str(mount.path), mount.source) == (PATH, "/dev/vdb1")
    assert all(PATH not in command for command in transport.commands)
    assert clock.slept == [10.0, 10.0]


@pytest.mark.parametrize(
    "answer",
    [
        CommandResult(1, ROW, ""),
        CommandResult(0, ROW.replace("volume", "volume/"), ""),
    ],
)
def test_unclaimable_output_never_claims_a_mount(answer: CommandResult) -> None:
    seen = observe_guest_mount(access_with(ScriptedSsh(results=[answer])), PATH)
    assert seen == Inconclusive.FAILED_READ


@pytest.mark.parametrize(
    ("answer", "timeout", "slept"),
    [
        (STACKED, 30.0, [10.0, 10.0, 10.0]),
        (NOT_MOUNTED, 25.0, [10.0, 10.0, 5.0]),
    ],
)
def test_no_exact_mount_is_reported_at_the_bound_never_past_it(
    answer: CommandResult,
    timeout: float,
    slept: list[float],
) -> None:
    clock = FakeClock()
    start = clock.now
    transport = ScriptedSsh(results=[answer])
    waiting = instant_waiting(clock, timeout=timeout)
    with pytest.raises(VolumeNotMountedError) as raised:
        wait_until_mounted(access_with(transport), PATH, waiting)
    message = str(raised.value)
    assert f"could not confirm a mount at {PATH}" in message
    assert "vast:4242" in message
    assert "nothing is mounted" not in message
    assert len(transport.commands) == 3
    assert clock.slept == slept
    assert clock.now == start + timeout


def test_a_success_that_arrives_after_the_deadline_is_not_accepted() -> None:
    clock = FakeClock()
    transport = SlowSsh(results=[MOUNTED])
    transport.clock = clock
    waiting = instant_waiting(clock, timeout=30.0)
    with pytest.raises(VolumeNotMountedError):
        wait_until_mounted(access_with(transport), PATH, waiting)
    assert len(transport.commands) == 1
