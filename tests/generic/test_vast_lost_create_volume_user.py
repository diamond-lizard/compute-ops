#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_vast_lost_create_volume_user.py
"""A lost instance create keeps its volume for a user it cannot tell apart."""

from typing import TYPE_CHECKING

from state_fixtures import viewed
from vast_rental_adapter_support import Rig
from vast_volume_create_support import FRESH, sent
from vast_volume_create_wire import LOST, VOLUMES, Creating
from vast_volume_readiness_support import GuestSsh

from compute_ops.core.rent_delivery_types import Status as Delivered

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse


class Taken(Creating):
    """Another instance, which no listing shows, takes the volume meanwhile."""

    def made(self, request: HttpRequest) -> HttpResponse:
        """List instance 5 on the volume from the instance create on."""
        self.left = [5]
        return super().made(request)


def test_an_unreadable_user_label_keeps_the_volume_of_a_lost_create(
    tmp_path: Path,
) -> None:
    wire = Taken()
    wire.reply, wire.lands = LOST, False
    rig = Rig(tmp_path, wire=wire, ssh=GuestSsh())
    done = rig.rent(FRESH).delivery
    assert done is not None
    assert done.status is Delivered.UNRESOLVED_INSTANCE
    assert sent(wire) == [("PUT", VOLUMES), ("PUT", "/api/v0/asks/77/")]
    assert "volume vast:55 is kept" in done.detail
    assert "used by vast:5" in done.detail
    with viewed(rig.access.root) as db:
        (row,) = db.execute("SELECT volume_cleanup FROM rental").fetchall()
    assert str(row[0]) == "retired"
    # Only a failure raised for another listed instance drops this line.
    assert done.blacklist_note.startswith("If you want later rentals to avoid")
