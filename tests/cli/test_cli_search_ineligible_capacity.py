#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_search_ineligible_capacity.py
"""Both search formats list unusable volume rows and say why each is unusable."""

import json
from typing import TYPE_CHECKING

from cli_search_support import READ, World
from cli_search_wire import ROOM, ROOMS, Wire
from test_cli_search_verification import column

from compute_ops.providers.vast.http_types import HttpResponse

if TYPE_CHECKING:
    from pathlib import Path

    import pytest

    from compute_ops.providers.vast.http_types import HttpRequest

ARGS = ("--provider", "vast", "--volume-offers", "--new-volume-gb", "8")
UNPRICED = "unpublished or invalid volume price terms"
SKEWED = "monthly and hourly prices disagree for the requested allocation"
SMALL = "insufficient or unverified volume capacity"
MIXED = [
    ROOM,
    {**ROOM, "id": 334, "storage_cost": None},
    {name: v for name, v in ROOM.items() if name != "storage_total_cost"} | {"id": 335},
    {**ROOM, "id": 336, "storage_total_cost": 0.002},
    {**ROOM, "id": 337, "disk_space": 4.0},
]
WHY = [None, UNPRICED, UNPRICED, SKEWED, SMALL]
IDS = [f"vast:{number}" for number in range(333, 338)]


class MixedWire(Wire):
    """Answer the capacity search with one usable row among unusable ones."""

    def send(self, request: HttpRequest) -> HttpResponse:
        """Replace the capacity rows; every other route answers as before."""
        if self.route(request) != ROOMS:
            return super().send(request)
        self.requests.append(request)
        return HttpResponse(200, json.dumps({"offers": MIXED}).encode())


def test_unusable_volume_offers_are_marked_in_both_formats(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    world = World(tmp_path, capsys, wire=MixedWire())
    code, out, err = world.run(READ, *ARGS, "--json")
    assert (code, err) == (0, "")
    found = json.loads(out)["volume_offers"]
    assert [row["qualified_id"] for row in found] == IDS
    assert [row["ineligible_reason"] for row in found] == WHY
    code, text, err = world.run(READ, *ARGS)
    assert (code, err) == (0, "")
    assert column(text, "Volume offer") == IDS
    assert column(text, "Ineligible") == [why or "-" for why in WHY]
