#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_held_interrupt_edges.py
"""A press before the cleanup began, and one which kills a child process."""

import signal
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from fake_openssh import FakeOpenSsh
from held_interrupt_rig import delivered, mismatch, rigged
from held_interrupt_support import BOTH, CONTINUES, press

from compute_ops.core.command_runner import CommandResult
from compute_ops.core.rent_delivery_types import Status

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.ssh_target import SshTarget

pytest_plugins = ("sigint_fixtures",)
pytestmark = pytest.mark.usefixtures("default_sigint")


class PressedError(OSError):
    """A failure whose wording is interrupted the first time it is asked for."""

    asked = 0

    def __str__(self) -> str:
        """Press Ctrl-C under Python's handler, once."""
        self.asked += 1
        if self.asked == 1:
            signal.raise_signal(signal.SIGINT)
        return "the disk is full"


def _failing(*_: object) -> SshTarget:
    raise PressedError


def test_a_press_before_the_cleanup_began_still_cleans_up(tmp_path: Path) -> None:
    site, ports, _, port = rigged(tmp_path, {})
    done = delivered(site, replace(ports, target=_failing))
    assert (done.status, port.sends) == (Status.INTERRUPTED, BOTH)
    assert done.cleanup is not None
    assert done.cleanup.surviving == ()
    both = "interrupted by the operator; the failure before it: the disk is full"
    assert both in done.detail


class Dying(FakeOpenSsh):
    """ssh-keygen fails during the startup, then is killed by a Ctrl-C."""

    reads = 0

    def keygen(self, path: Path) -> CommandResult:
        """Leave the pin write pending, die with the press, then answer."""
        self.reads += 1
        if self.reads == 1:
            return CommandResult(1, "", "unreadable")
        if self.reads == 2:
            press()
            return CommandResult(-signal.SIGINT, "", "")
        return super().keygen(path)


def test_a_killed_key_reader_is_run_again_and_cleanup_goes_on(
    tmp_path: Path,
) -> None:
    fake, world = Dying(), mismatch()
    world.fake = fake  # before the ports take their reader from it
    site, ports, steps, port = rigged(tmp_path, {}, world=world)
    done = delivered(site, ports)
    assert (fake.reads, port.sends) == (3, BOTH)
    assert (done.status, done.held_back) == (Status.FAILED, True)
    assert steps.seen.count(CONTINUES) == 1
