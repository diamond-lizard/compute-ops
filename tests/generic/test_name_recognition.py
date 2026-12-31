#!/usr/bin/env python3
# Check with make pytest that short and long names are recognised and recovered.
"""Real state and the Vast adapter; a near miss is never taken for our own."""

from typing import TYPE_CHECKING
from urllib.parse import urlsplit

import pytest
from attempt_support import EMPTY_PINS
from fake_access import nothing_recorded
from fake_transport import lost_connection
from state_support import ACCOUNT, staged
from vast_rental_adapter_support import Rig
from vast_rental_wire_support import Wire

from compute_ops.core.name_choice import NameRefusedError
from compute_ops.core.rent_types import Status
from compute_ops.core.state.creation_result import adopt_manual
from compute_ops.core.state.database import change, snapshot
from compute_ops.core.state.resources import Observation, Target
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.unrecorded_instances import unrecorded_instances
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.vast.http_types import HttpResponse

if TYPE_CHECKING:
    from pathlib import Path

NINE = ResourceId("vast", "9")
LONGER = "a" * 31
OURS = ["compute_ops_0000beef", f"compute_ops_{'ab' * 16}", f"{LONGER}_{'ab' * 16}"]
NEAR = ["compute_ops_0000bee", "compute_ops_0000beef0", "compute_ops_0000BEEF"]


@pytest.mark.parametrize("label", OURS, ids=["short", "long", "long-prefix"])
def test_a_listed_name_without_a_record_is_ours_and_adoptable(
    tmp_path: Path, label: str
) -> None:
    path, owner, first = staged(tmp_path)
    prefix = label.rpartition("_")[0]
    with snapshot(path) as db:
        found = unrecorded_instances(db, "vast", {NINE: label}, prefix)
    assert found == ((NINE, label),)
    target = Target(NINE, ResourceKind.INSTANCE, label)
    with change(path, owner, first, ACCOUNT) as db:
        saved = adopt_manual(db, ACCOUNT, Observation(target, 1, EMPTY_PINS), prefix)
    assert saved.target.label == label


@pytest.mark.parametrize("label", NEAR)
def test_a_near_miss_is_neither_ours_nor_adoptable(tmp_path: Path, label: str) -> None:
    path, owner, first = staged(tmp_path)
    with snapshot(path) as db:
        assert unrecorded_instances(db, "vast", {NINE: label}, "compute_ops") == ()
    target = Target(NINE, ResourceKind.INSTANCE, label)
    with (
        pytest.raises(StateError, match="complete tool label"),
        change(path, owner, first, ACCOUNT) as db,
    ):
        adopt_manual(db, ACCOUNT, Observation(target, 1, EMPTY_PINS), "compute_ops")


class Unreadable(Wire):
    """Refuse the third listing, which is the one a name is checked against."""

    listings = 0

    def listing(self) -> HttpResponse:
        """Answer the two rental checks, then refuse."""
        self.listings += 1
        if self.listings < 3:
            return super().listing()
        return HttpResponse(403, b'{"msg": "no"}')


def test_a_listing_which_fails_at_the_name_check_rents_nothing(tmp_path: Path) -> None:
    wire = Unreadable()
    rig = Rig(tmp_path, wire=wire)
    with pytest.raises(NameRefusedError, match="could not be read completely"):
        rig.rent()
    assert (wire.listings, wire.sent("PUT")) == (3, [])
    assert nothing_recorded(rig.access.root)


def test_a_lost_reply_is_recovered_by_the_checked_short_name(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    rig.wire.reply = lost_connection()
    result = rig.rent()
    assert result.status is Status.RENTED
    assert result.delivery is not None
    assert result.delivery.instance is not None
    (create,) = rig.wire.sent("PUT")
    before = rig.wire.requests[rig.wire.requests.index(create) - 1]
    assert urlsplit(before.url).path == "/api/v1/instances/"
    label = result.delivery.instance.target.label
    assert rig.wire.record is not None
    assert (rig.wire.record["label"], len(label)) == (label, 20)
