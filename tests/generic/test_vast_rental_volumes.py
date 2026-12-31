#!/usr/bin/env python3
# Check what a whole Vast rental does with and without a volume.
"""The library reads no volume for an instance alone; volume requests are refused."""

from dataclasses import replace
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

import pytest
from rental_selection_support import mounted
from rental_selection_terms_support import ASK
from vast_rental_adapter_support import Rig
from vast_rental_wire_support import Wire, answer

from compute_ops.core.rent_types import Status
from compute_ops.core.rental_selection_types import Refusal, SelectionError
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.rental_selection_types import RentalSelection
    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

LISTING = "/api/v0/volumes/"
ROW: dict[str, object] = {
    "id": 9,
    "machine_id": 20,
    "name": "attempt",
    "disk_space": 200,
    "storage_cost": 0,
    "instances": [],
    "status": "active",
}
ASKED = {
    "new": (
        replace(ASK, policy=mounted(), new_volume_gb=128),
        "verified only as unsupported",
    ),
    "existing": (
        replace(ASK, policy=mounted(existing=ResourceId("vast", "9"))),
        "renting with existing volume vast:9 is not supported yet",
    ),
}
USERS = {
    "listed": ([{"id": 9}], "volume vast:9 is in use by 5"),
    "unreadable": ("?", "attachments of volume vast:9 are unknown"),
}


class VolumeWire(Wire):
    """A rental wire that also lists volume 9."""

    def send(self, request: HttpRequest) -> HttpResponse:
        """Answer the volume listing here and every other route as a rental."""
        route = (request.method, urlsplit(request.url).path)
        if route != ("GET", LISTING):
            return super().send(request)
        self.requests.append(request)
        return answer({"volumes": [ROW]})


def paths(wire: Wire) -> list[str]:
    return [urlsplit(sent.url).path for sent in wire.requests]


def test_an_instance_only_rental_never_asks_about_volumes(tmp_path: Path) -> None:
    rig = Rig(tmp_path, wire=VolumeWire())
    assert rig.rent().status is Status.RENTED
    assert len(rig.wire.sent("PUT")) == 1
    assert not [path for path in paths(rig.wire) if "volume" in path]


@pytest.mark.parametrize(("info", "text"), USERS.values(), ids=USERS)
def test_a_listed_instance_keeps_an_existing_volume_from_being_free(
    tmp_path: Path, info: object, text: str
) -> None:
    rig = Rig(tmp_path, wire=VolumeWire())
    rig.wire.record = {"id": 5, "actual_status": "running", "volume_info": info}
    with pytest.raises(SelectionError, match=text):
        rig.rent(ASKED["existing"][0])
    assert not rig.wire.sent("PUT")


@pytest.mark.parametrize(("named", "text"), ASKED.values(), ids=ASKED)
def test_a_volume_request_is_refused_before_consent(
    tmp_path: Path, named: RentalSelection, text: str
) -> None:
    rig, asked = Rig(tmp_path, wire=VolumeWire()), list[Rig]()
    with pytest.raises(SelectionError) as caught:
        rig.rent(named, change=asked.append)
    assert caught.value.reason is Refusal.VOLUME
    assert text in str(caught.value)
    assert not asked
    assert not rig.wire.sent("PUT")
