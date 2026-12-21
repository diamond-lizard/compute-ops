#!/usr/bin/env python3
# Check each connection's host-key trust and that nothing is created.
"""Tests for which trust each connection carries, and what the transport touches."""

from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from fake_ssh import target

from compute_ops.core.checked_copy import CopyFailedError
from compute_ops.core.command_runner import CommandResult
from compute_ops.core.openssh_options import HostKeyTrust
from compute_ops.core.openssh_transport import OpenSshTransport
from compute_ops.core.ssh_transport import Reachability
from compute_ops.core.state.pin_slots import PinSlotError
from compute_ops.core.unverified_pin import UnverifiedPinError

if TYPE_CHECKING:
    from collections.abc import Sequence


class Asked:
    """Records every command it is given and fails each with one status."""

    def __init__(self, status: int = 255) -> None:
        """Start with nothing asked."""
        self.status = status
        self.commands: list[list[str]] = []

    def __call__(self, command: Sequence[str]) -> CommandResult:
        """Record the command and answer as an instance still booting would."""
        self.commands.append(list(command))
        return CommandResult(self.status, "", "Connection refused")


def test_a_probe_is_strict_unless_the_bootstrap_mode_was_asked_for(
    tmp_path: Path,
) -> None:
    asked = Asked()
    path = tmp_path / "slot"
    found = OpenSshTransport(path, asked).probe(target())
    OpenSshTransport(path, asked, trust=HostKeyTrust.BOOTSTRAP).probe(target())
    assert found.outcome is Reachability.UNREACHABLE
    assert asked.commands[0][-1] == "true"
    assert "StrictHostKeyChecking=yes" in asked.commands[0]
    assert "StrictHostKeyChecking=accept-new" in asked.commands[1]


def test_commands_and_uploads_are_strict_even_after_a_bootstrap_probe(
    tmp_path: Path,
) -> None:
    asked = Asked(0)
    transport = OpenSshTransport(tmp_path / "slot", asked, trust=HostKeyTrust.BOOTSTRAP)
    transport.run(target(), "ls")
    transport.upload(target(), Path("in.txt"), "/root/in.txt")
    assert len(asked.commands) == 2
    for command in asked.commands:
        assert "StrictHostKeyChecking=yes" in command
        assert "StrictHostKeyChecking=accept-new" not in command


def test_an_upload_that_scp_reports_as_failed_is_refused(tmp_path: Path) -> None:
    transport = OpenSshTransport(tmp_path / "slot", Asked(1))
    with pytest.raises(CopyFailedError) as refused:
        transport.upload(target(), Path("in.txt"), "/root/in.txt")
    assert refused.value.status == 1
    assert str(refused.value) == "scp exited with 1"


@pytest.mark.parametrize("name", ["a b", "a%d", "a$HOME", "a'b", 'a"b', "a\\b"])
def test_a_known_hosts_path_ssh_would_split_or_expand_is_never_used(
    tmp_path: Path, name: str
) -> None:
    asked = Asked(0)
    transport = OpenSshTransport(tmp_path / name, asked)
    with pytest.raises(PinSlotError):
        transport.run(target(), "ls")
    with pytest.raises(PinSlotError):
        transport.upload(target(), Path("in.txt"), "/root/in.txt")
    assert asked.commands == []


def test_a_destination_that_could_be_an_option_is_never_probed(tmp_path: Path) -> None:
    asked = Asked(0)
    with pytest.raises(UnverifiedPinError):
        OpenSshTransport(tmp_path / "slot", asked).probe(target(host="a b"))
    assert asked.commands == []


def test_the_transport_never_creates_any_directory(tmp_path: Path) -> None:
    path = tmp_path / "missing" / "known-hosts" / "slot"
    transport = OpenSshTransport(path, Asked(0))
    transport.probe(target())
    transport.run(target(), "ls")
    transport.upload(target(), Path("in.txt"), "/root/in.txt")
    assert sorted(tmp_path.iterdir()) == []
