#!/usr/bin/env python3
# Check the rentals after one whose instance was never shown and stays pending.
"""Scripted HTTP and fake time around a real rental and its real state."""

from typing import TYPE_CHECKING

from sighting_support import seen_ids, unseen
from test_unseen_startup import Hiding
from vast_rental_adapter_support import Rig
from vast_rental_wire_support import NEW

from compute_ops.core.rent_types import Status

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse


class Unreadable(Hiding):
    """Listings can no longer be read once the delete has been sent."""

    def send(self, request: HttpRequest) -> HttpResponse:
        """Answer as before, then lose the listing after a delete."""
        answered = super().send(request)
        if request.method == "DELETE":
            self.listed = None
        return answered


def test_a_never_shown_instance_blocks_until_a_later_run_sees_it(
    tmp_path: Path,
) -> None:
    wire = Unreadable(range(10**6), listed=False)
    rig = Rig(tmp_path, wire=wire)
    assert rig.rent().status is Status.FOLLOW_UP
    assert (len(wire.sent("DELETE")), unseen(rig.access.root)) == (1, [str(NEW)])
    refused = rig.rent()
    assert refused.status is Status.BLOCKED
    assert f"instance vast:{NEW}" in refused.detail
    assert "/hour" in refused.detail
    wire.misses, wire.listed = (), True
    first = rig.rent()
    assert first.status is Status.BLOCKED
    assert "for the first time" in first.detail
    assert (len(wire.sent("PUT")), seen_ids(rig.access.root)) == (1, [str(NEW)])
