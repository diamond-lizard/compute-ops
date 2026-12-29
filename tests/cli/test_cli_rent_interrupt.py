#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_rent_interrupt.py
"""The command keeps cleaning up after one Ctrl-C and stops after two."""

from typing import TYPE_CHECKING
from urllib.parse import urlsplit

import pytest
from auto_blacklist_support import ONE
from auto_blacklist_text import LIMIT_REASON, added_line
from cli_rent_support import Machine
from cli_rent_wire import RentWire
from held_interrupt_support import NOTED, press
from vast_rental_wire_support import answer

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

pytest_plugins = ("sigint_fixtures",)
pytestmark = pytest.mark.usefixtures("default_sigint")


class Pressed(RentWire):
    """Press Ctrl-C so many times as the first delete arrives."""

    presses = 0

    def send(self, request: HttpRequest) -> HttpResponse:
        """Answer a delete here and every other route as a rental."""
        if (request.method, urlsplit(request.url).path) != ("DELETE", ONE):
            return super().send(request)
        self.requests.append(request)
        times, self.presses = self.presses, 0
        for _ in range(times):
            press()
        self.record = None
        return answer({"success": True})


def _machine(folder: Path, presses: int) -> tuple[Machine, Pressed]:
    wire = Pressed()
    wire.presses = presses
    machine = Machine(folder, wire=wire)
    machine.rig.ssh.up = False
    return machine, wire


def test_one_press_prints_the_whole_result(tmp_path: Path) -> None:
    machine, wire = _machine(tmp_path, 1)
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 1, done.stderr
    assert done.stderr.count("compute-ops now tries to delete") == 1
    assert done.stderr.count(NOTED) == 1
    assert "Settled: " in done.stderr
    assert added_line(LIMIT_REASON) in done.stderr
    assert "rent-instance was interrupted" not in done.stderr
    assert (machine.creates(), len(wire.sent("DELETE"))) == (1, 1)


def test_two_presses_stop_with_the_notice_and_a_later_rent_cleans_up(
    tmp_path: Path,
) -> None:
    machine, wire = _machine(tmp_path, 2)
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 1, done.stderr
    assert done.stderr.count(NOTED) == 1
    assert "rent-instance was interrupted" in done.stderr
    assert "Traceback" not in done.stderr
    assert len(wire.sent("DELETE")) == 1
    again = machine.run("vast:77")
    assert wire.record is None
    assert (machine.creates(), len(wire.sent("DELETE"))) == (1, 2)
    assert again.exit_code == 1, again.stderr
    for said in ("Earlier rental ", "Settled: ", "not a terminal"):
        assert said in again.stderr
