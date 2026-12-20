#!/usr/bin/env python3
# Check each connection's host-key trust and that nothing is created.
"""Tests for which trust each connection carries, and what the transport touches."""

from pathlib import Path
from typing import TYPE_CHECKING

from fake_ssh import target

from compute_ops.core.command_runner import CommandResult
from compute_ops.core.openssh_options import HostKeyTrust
from compute_ops.core.openssh_transport import OpenSshTransport
from compute_ops.core.ssh_transport import Reachability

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


def test_a_probe_asks_for_nothing_more_than_a_connection(tmp_path: Path) -> None:
    asked = Asked()
    transport = OpenSshTransport(tmp_path / "slot", asked)
    assert transport.probe(target()).outcome is Reachability.UNREACHABLE
    assert asked.commands[0][-1] == "true"


def test_a_probe_is_strict_unless_the_bootstrap_mode_was_asked_for(
    tmp_path: Path,
) -> None:
    asked = Asked()
    path = tmp_path / "slot"
    OpenSshTransport(path, asked).probe(target())
    OpenSshTransport(path, asked, trust=HostKeyTrust.BOOTSTRAP).probe(target())
    assert "StrictHostKeyChecking=yes" in asked.commands[0]
    assert "StrictHostKeyChecking=accept-new" in asked.commands[1]


def test_commands_and_uploads_are_strict_even_after_a_bootstrap_probe(
    tmp_path: Path,
) -> None:
    asked = Asked()
    transport = OpenSshTransport(tmp_path / "slot", asked, trust=HostKeyTrust.BOOTSTRAP)
    transport.run(target(), "ls")
    transport.upload(target(), Path("in.txt"), "/root/in.txt")
    assert len(asked.commands) == 2
    for command in asked.commands:
        assert "StrictHostKeyChecking=yes" in command
        assert "StrictHostKeyChecking=accept-new" not in command


def test_the_transport_never_creates_any_directory(tmp_path: Path) -> None:
    path = tmp_path / "missing" / "known-hosts" / "slot"
    transport = OpenSshTransport(path, Asked())
    transport.probe(target())
    transport.run(target(), "ls")
    transport.upload(target(), Path("in.txt"), "/root/in.txt")
    assert sorted(tmp_path.iterdir()) == []
