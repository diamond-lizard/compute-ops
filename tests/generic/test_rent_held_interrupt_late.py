#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_held_interrupt_late.py
"""A press held before the start line leaves that line to say the next one stops."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from held_interrupt_rig import delivered, mismatch, rigged
from held_interrupt_support import BOTH, CONTINUES, press

from compute_ops.core.rent_delivery_types import Status

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.ssh_target import SshTarget

pytest_plugins = ("sigint_fixtures",)
pytestmark = pytest.mark.usefixtures("default_sigint")


class Late(str):
    """A reason whose first rewording presses: by then Ctrl-C is held back."""

    __slots__ = ("pressed",)

    def __str__(self) -> str:
        """Press once, then give the text."""
        if not getattr(self, "pressed", False):
            self.pressed = True
            press()
        return "the disk is full"


class LateError(OSError):
    """A failure which words itself with a ``Late`` reason."""

    def __str__(self) -> str:
        """Return the reason, unread."""
        return Late("the disk is full")


def _failing(*_: object) -> SshTarget:
    raise LateError


def test_a_press_before_the_start_line_says_that_the_next_one_stops(
    tmp_path: Path,
) -> None:
    site, ports, steps, port = rigged(tmp_path, {}, world=mismatch())
    done = delivered(site, replace(ports, target=_failing))
    assert (done.status, done.held_back, port.sends) == (Status.FAILED, True, BOTH)
    line = (
        "Rental startup ended: the disk is full. compute-ops now tries to delete "
        "what this rental created: instance vast:4242, volume vast:0011. Ctrl-C "
        "now: the next press stops this, and what is not yet deleted may then keep "
        "billing."
    )
    assert [x for x in steps.seen if "Ctrl-C" in x] == [CONTINUES, line]
