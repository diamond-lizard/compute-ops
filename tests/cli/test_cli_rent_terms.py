#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_rent_terms.py
"""A difference from the accepted terms is shown and changes no outcome."""

from typing import TYPE_CHECKING

from cli_rent_support import Machine
from cli_rent_wire import RentWire
from rented_terms_support import DIFFERING, DISK, PRICE, UNDO, warnings

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse


class Differing(RentWire):
    """The created instance reports another price and disk than were accepted."""

    def made(self, request: HttpRequest) -> HttpResponse:
        """Create as usual, then report the differing terms."""
        reply = super().made(request)
        self.record = {**(self.record or {}), **DIFFERING}
        return reply


def test_a_difference_warns_on_both_streams_and_still_succeeds(
    tmp_path: Path,
) -> None:
    machine = Machine(tmp_path, wire=Differing())
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 0, done.stderr
    assert "Rented instance vast:4242" in done.stdout
    assert warnings(done.stderr) == [PRICE + UNDO, DISK + UNDO]
    assert warnings(done.stdout) == [PRICE + UNDO, DISK + UNDO]
    assert machine.creates() == 1
    assert machine.rig.wire.sent("DELETE") == []
