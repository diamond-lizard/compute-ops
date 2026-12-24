#!/usr/bin/env python3
# Check a record without an endpoint followed by reads that omit the instance.
"""Scripted HTTP and fake time around a real rental and its real state."""

from typing import TYPE_CHECKING
from urllib.parse import urlsplit

import pytest
from sighting_support import seen_ids
from test_unseen_startup import ONE, Hiding
from vast_rental_adapter_support import Rig
from vast_rental_wire_support import NEW

from compute_ops.core.rent_types import Status

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse


class NoEndpoint(Hiding):
    """The first detail read shows the record with no endpoint yet."""

    def send(self, request: HttpRequest) -> HttpResponse:
        """Strip the endpoint from the record until it was read once."""
        record = self.record
        if record is None or self.reads or urlsplit(request.url).path != ONE[1]:
            return super().send(request)
        self.record = {k: v for k, v in record.items() if not k.startswith("ssh_")}
        response = super().send(request)
        self.record = record
        return response


@pytest.mark.parametrize(
    ("listed", "status"), [(True, Status.RENTED), (False, Status.FOLLOW_UP)]
)
def test_only_an_instance_a_listing_also_omits_fails(
    tmp_path: Path, status: Status, *, listed: bool
) -> None:
    wire = NoEndpoint(range(2, 4) if listed else range(2, 10**6), listed=listed)
    rig = Rig(tmp_path, wire=wire)
    assert rig.rent().status is status
    assert seen_ids(rig.access.root) == [str(NEW)]
    assert len(wire.sent("DELETE")) == (0 if listed else 1)
