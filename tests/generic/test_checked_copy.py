#!/usr/bin/env python3
# Check a verified copy-back uses a private record and refuses before copying.
"""Exact match copies once against the private record; every refusal copies nothing."""

from typing import TYPE_CHECKING

import pytest
from checked_provider import ScriptedVerifier, instance_at, provider
from checked_support import PIN_LINE, RecordingRunner, kept_pin

from compute_ops.core.checked_copy import CopyFailedError, UnsafeCopyPathError
from compute_ops.core.command_runner import CommandResult
from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.providers.vast.checked_connection import copy_checked

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

REMOTE = "/data/my report: 1.csv"
DENIED = CommandResult(3, "", "denied https://private.example/token")


class Ending(RecordingRunner):
    """Records the call, then returns or raises its ``outcome``."""

    outcome: CommandResult | Exception = DENIED

    def __call__(self, command: Sequence[str]) -> CommandResult:
        """Record the call, then end it as scripted."""
        super().__call__(command)
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


@pytest.mark.parametrize("carried", [True, False])
def test_an_exact_match_copies_once_against_a_private_record(
    tmp_path: Path, *, carried: bool
) -> None:
    held = kept_pin(tmp_path, carried=carried)
    access, _ = provider(held)
    runner = RecordingRunner()
    copy_checked(access, held.identity, REMOTE, "out dir/a.csv", runner)
    [command] = runner.commands
    assert command[:3] == ["scp", "-F", "/dev/null"]
    assert "StrictHostKeyChecking=yes" in command
    assert "Port=100" in command
    assert command[-4:-2] == ["-s", "--"]
    assert command[-3:] == ["--", f"root@proxy:{REMOTE}", "./out dir/a.csv"]
    assert (runner.records, runner.modes) == ([PIN_LINE], [0o600])
    assert not runner.paths[0].parent.exists()


@pytest.mark.parametrize(
    ("outcome", "error", "message"),
    [(DENIED, CopyFailedError, "scp exited with 3"), (OSError("no"), OSError, "no")],
)
def test_a_failed_copy_is_refused_cleanly_and_leaves_no_private_record(
    tmp_path: Path, outcome: CommandResult | Exception, error: type, message: str
) -> None:
    held = kept_pin(tmp_path, carried=False)
    access, _ = provider(held)
    runner = Ending()
    runner.outcome = outcome
    with pytest.raises(error) as refused:
        copy_checked(access, held.identity, REMOTE, ".", runner)
    assert str(refused.value) == message
    assert len(runner.commands) == 1
    assert list(access.workspace.iterdir()) == []


@pytest.mark.parametrize(("path", "destination"), [("/d/*", "."), (REMOTE, "")])
def test_an_ambiguous_path_runs_nothing_and_leaves_no_private_record(
    tmp_path: Path, path: str, destination: str
) -> None:
    held = kept_pin(tmp_path, carried=False)
    verifier = ScriptedVerifier()
    access, transport = provider(held, verifier=verifier)
    runner = RecordingRunner()
    with pytest.raises(UnsafeCopyPathError):
        copy_checked(access, held.identity, path, destination, runner)
    assert (runner.commands, verifier.clients) == ([], [])
    assert transport.requests == []
    assert list(access.workspace.iterdir()) == []


@pytest.mark.parametrize(
    "instance", [instance_at("proxy", 101), instance_at("-oProxyCommand=x", 100)]
)
def test_a_changed_endpoint_copies_nothing(tmp_path: Path, instance: str) -> None:
    held = kept_pin(tmp_path, carried=False)
    access, _ = provider(held, instance=instance)
    runner = RecordingRunner()
    with pytest.raises(UnverifiedPinError):
        copy_checked(access, held.identity, REMOTE, ".", runner)
    assert runner.commands == []
