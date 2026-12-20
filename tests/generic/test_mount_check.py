"""Tests for confirming a volume is genuinely mounted before anything uses it."""

import pytest
from fake_ssh import ScriptedSsh, target
from fake_waiting import FakeClock, instant_waiting

from compute_ops.core.command_runner import CommandResult
from compute_ops.core.instance_access import Access
from compute_ops.core.mount_check import (
    VolumeNotMountedError,
    is_mounted,
    mount_check_command,
    wait_until_mounted,
)

MOUNTED = CommandResult(0, "", "")
NOT_MOUNTED = CommandResult(1, "", "")


def access_with(transport: ScriptedSsh) -> Access:
    """Return everything needed to reach the instance in these tests."""
    return Access(transport=transport, target=target())


def test_the_kernel_s_own_list_of_mounts_is_what_is_asked() -> None:
    transport = ScriptedSsh(results=[MOUNTED])
    assert is_mounted(access_with(transport), "/volume")
    asked = transport.commands[0]
    assert "/proc/mounts" in asked
    assert "test -d /volume" in asked


def test_a_path_with_awkward_characters_is_quoted() -> None:
    asked = mount_check_command("/mnt/a b")
    assert "'/mnt/a b'" in asked
    assert "' /mnt/a b '" in asked


def test_an_empty_directory_where_a_volume_should_be_is_not_mounted() -> None:
    transport = ScriptedSsh(results=[NOT_MOUNTED])
    assert not is_mounted(access_with(transport), "/volume")


def test_a_mount_that_appears_a_little_later_is_waited_for() -> None:
    clock = FakeClock()
    transport = ScriptedSsh(results=[NOT_MOUNTED, NOT_MOUNTED, MOUNTED])
    wait_until_mounted(access_with(transport), "/volume", instant_waiting(clock))
    assert clock.slept == [10.0, 10.0]


def test_a_volume_that_never_mounts_is_reported_rather_than_relied_on() -> None:
    clock = FakeClock()
    transport = ScriptedSsh(results=[NOT_MOUNTED])
    with pytest.raises(VolumeNotMountedError) as raised:
        wait_until_mounted(
            access_with(transport),
            "/volume",
            instant_waiting(clock, timeout=30.0),
        )
    assert "/volume" in str(raised.value)
    assert "vast:4242" in str(raised.value)
    assert "left running" in str(raised.value)
