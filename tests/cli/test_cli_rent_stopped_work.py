#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_rent_stopped_work.py
"""An error while cleaning an earlier rental prints what may still bill."""

from typing import TYPE_CHECKING
from urllib.parse import urlsplit

import pytest
from cli_rent_support import Machine
from cli_rent_wire import RentWire

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

FULL = "No space left on device"


class Undeletable(RentWire):
    """Raise ``failure`` at each instance delete."""

    failure: type[BaseException] = OSError

    def send(self, request: HttpRequest) -> HttpResponse:
        """Record a delete and raise; answer every other route as a rental."""
        if (request.method, urlsplit(request.url).path) != (
            "DELETE",
            "/api/v0/instances/4242/",
        ):
            return super().send(request)
        self.requests.append(request)
        raise self.failure(FULL)


@pytest.mark.parametrize(
    ("failure", "first_line"),
    [
        (OSError, f"Error: {FULL}\nThe recheck of earlier rental "),
        (KeyboardInterrupt, "rent-instance was interrupted"),
    ],
)
def test_a_stopped_cleanup_of_an_earlier_rental_is_printed(
    tmp_path: Path, failure: type[BaseException], first_line: str
) -> None:
    wire = Undeletable()
    machine = Machine(tmp_path, wire=wire)
    machine.rig.ssh.up = False
    first = machine.run("vast:77", "--yes")
    assert first.exit_code == 1, first.stderr
    assert (machine.creates(), len(wire.sent("DELETE"))) == (1, 1)
    wire.failure = failure
    done = machine.run("vast:77")
    assert done.exit_code == 1, done.stderr
    assert (machine.creates(), len(wire.sent("DELETE"))) == (1, 2)
    for said in (
        first_line,
        "The recheck of earlier rental ",
        "check `compute-ops status` and the Vast console.",
        "to delete: compute-ops destroy-instance vast:4242",
    ):
        assert said in done.stderr
