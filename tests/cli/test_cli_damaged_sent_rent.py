#!/usr/bin/env python3
# Check what a failed rental advises without a terminal over a sound record.
"""The release command is named where it can read the attempt."""

import io
from dataclasses import replace
from typing import TYPE_CHECKING

from cli_rent_support import Machine
from fake_terminal import unexpected_prompt

from compute_ops.api_interaction import Terminal
from compute_ops.providers.vast.http_types import NetworkFailureError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.cli.rent_host import RentHost


class _Unattended(Machine):
    """A machine where nobody is there to choose retry or quit."""

    def host(self) -> RentHost:
        """Give the retry question a stream which is not a terminal."""
        nobody = Terminal(unexpected_prompt, None, io.StringIO())
        return replace(super().host(), retry=nobody)


def test_a_readable_attempt_is_offered_for_release(tmp_path: Path) -> None:
    machine = _Unattended(tmp_path)
    url = "https://console.vast.ai/api/v0/asks/77/"
    machine.wire.lands = False
    machine.wire.reply = NetworkFailureError("PUT", url, "lost")
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 1, (done.stderr, done.exception)
    assert "forget --rental-attempt" in done.output
