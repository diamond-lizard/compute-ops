#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_vast_volume_create_later.py
"""What an unresolved volume create reports, and what a later run recovers."""

from typing import TYPE_CHECKING

import pytest
from state_fixtures import viewed
from vast_rental_wire_support import answer
from vast_volume_create_support import FRESH, attempts, rig_of, sent
from vast_volume_create_wire import LOST, VOLUMES

from compute_ops.core.rent_delivery_types import Status as Delivered
from compute_ops.core.rent_types import Status

if TYPE_CHECKING:
    from pathlib import Path

    from vast_rental_adapter_support import Rig


def _named(rig: Rig) -> str | None:
    """Return the ID the create reply named, as the state keeps it."""
    with viewed(rig.access.root) as db:
        (row,) = db.execute("SELECT named_id FROM volume_terms").fetchall()
    return None if row[0] is None else str(row[0])


def test_without_a_match_the_unnamed_volumes_are_named(tmp_path: Path) -> None:
    rig, wire = rig_of(tmp_path)
    wire.listed = False
    wire.others.append({"id": 9, "machine_id": 20, "instances": []})
    done = rig.rent(FRESH).delivery
    assert done is not None
    assert done.status is Delivered.UNRESOLVED_VOLUME
    assert "these volumes have none: vast:9" in done.detail


@pytest.mark.parametrize("machine", [20, 21], ids=["same", "other"])
def test_a_later_run_recovers_only_a_volume_on_the_requested_machine(
    tmp_path: Path, machine: int
) -> None:
    rig, wire = rig_of(tmp_path)
    wire.volume_reply, wire.listed = LOST, False
    first = rig.rent(FRESH).delivery
    assert first is not None
    assert first.status is Delivered.UNRESOLVED_VOLUME
    wire.listed = True
    assert wire.row is not None
    wire.row["machine_id"] = machine
    second = rig.rent()
    assert second.status is Status.BLOCKED
    assert [made.url.endswith(VOLUMES) for made in wire.sent("PUT")] == [True]
    ((_, status, native),) = attempts(rig)
    expected = ("confirmed", "55") if machine == 20 else ("unclear", None)
    assert (status, native) == expected


@pytest.mark.parametrize("listed_as", [55, 56], ids=["named", "another"])
def test_a_later_run_accepts_only_the_id_the_reply_named(
    tmp_path: Path, listed_as: int
) -> None:
    rig, wire = rig_of(tmp_path)
    wire.listed = False
    first = rig.rent(FRESH).delivery
    assert first is not None
    assert first.status is Delivered.UNRESOLVED_VOLUME
    assert _named(rig) == "55"
    wire.listed = True
    assert wire.row is not None
    wire.row["id"] = listed_as
    assert rig.rent().status is Status.BLOCKED
    ((_, status, native),) = attempts(rig)
    deleted = ("DELETE", VOLUMES) in sent(wire)
    taken = ("confirmed", "55", True)
    expected = taken if listed_as == 55 else ("unclear", None, False)
    assert (status, native, deleted) == expected


def test_a_wrong_named_id_records_and_deletes_nothing_in_a_later_run(
    tmp_path: Path,
) -> None:
    rig, wire = rig_of(tmp_path)
    wire.volume_reply = answer({"success": True, "volume_name": "V.56"})
    first = rig.rent(FRESH).delivery
    assert first is not None
    assert first.status is Delivered.UNRESOLVED_VOLUME
    assert rig.rent().status is Status.BLOCKED
    assert _named(rig) == "56"
    assert sent(wire) == [("PUT", VOLUMES)]
    assert attempts(rig) == [("volume", "unclear", None)]
    with viewed(rig.access.root) as db:
        assert db.execute("SELECT * FROM resource").fetchall() == []
