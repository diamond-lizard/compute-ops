#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_vast_rental_shared_volume.py
"""A new volume seen listing another instance is kept until it is destroyed."""

from typing import TYPE_CHECKING

import pytest
from state_fixtures import viewed
from vast_volume_create_support import FRESH, rig_of, sent
from vast_volume_create_wire import ONE, VOLUMES
from vast_volume_readiness_support import GuestSsh

from compute_ops.api_outcomes import Blacklisting
from compute_ops.core.rent_delivery_types import Status as Delivered
from compute_ops.core.rent_types import Status

if TYPE_CHECKING:
    from pathlib import Path

    from vast_rental_adapter_support import Rig

CREATES = [("PUT", VOLUMES), ("PUT", "/api/v0/asks/77/")]
GONE_ALONE = [*CREATES, ("DELETE", ONE)]


def _cleanup_of(rig: Rig) -> str:
    """Return what the state says automatic cleanup owes the fresh volume."""
    with viewed(rig.access.root) as db:
        (row,) = db.execute("SELECT volume_cleanup FROM rental").fetchall()
    return str(row[0])


@pytest.mark.parametrize("exited", [False, True], ids=["mount-check", "startup"])
def test_a_shared_new_volume_is_recorded_as_kept_before_the_instance_delete(
    tmp_path: Path, *, exited: bool
) -> None:
    rig, wire = rig_of(tmp_path)
    wire.sharers, wire.exited = [5], exited
    saved: list[str] = []
    wire.at_delete = lambda: saved.append(_cleanup_of(rig))
    done = rig.rent(FRESH).delivery
    assert done is not None
    assert done.status is Delivered.FAILED
    assert sent(wire) == GONE_ALONE
    assert saved == [_cleanup_of(rig)] == ["retired"]
    # A failed startup lists the machine; the shared volume alone offers nothing.
    expected = Blacklisting.ADDED if exited else Blacklisting.NOT_APPLICABLE
    assert done.blacklisting is expected
    assert exited or done.blacklist_note == ""
    assert "volume vast:55 is kept" in done.detail
    assert "used by vast:5" in done.detail
    assert "to delete: compute-ops destroy-volume vast:55" in done.detail
    assert isinstance(rig.ssh, GuestSsh)
    assert rig.ssh.mount_reads() == 0


@pytest.mark.parametrize(
    ("exited", "before", "after"),
    [(False, [5], []), (True, [], [5])],
    ids=["gone-before-resume", "first-seen-on-resume"],
)
def test_a_resumed_cleanup_never_deletes_a_shared_new_volume(
    tmp_path: Path, *, exited: bool, before: list[int], after: list[int]
) -> None:
    rig, wire = rig_of(tmp_path)
    wire.sharers, wire.exited = before, exited

    def stop() -> None:
        wire.at_delete = lambda: None
        raise KeyboardInterrupt

    wire.at_delete = stop
    with pytest.raises(KeyboardInterrupt):
        rig.rent(FRESH)
    assert wire.record is not None
    wire.sharers, wire.offers = after, []  # recovery runs, then nothing is rented
    assert rig.rent().status is Status.BLOCKED
    assert sent(wire) == [*GONE_ALONE, ("DELETE", ONE)]
    assert wire.row is not None
    assert _cleanup_of(rig) == "retired"


def test_a_listing_which_lags_with_only_our_instance_keeps_nothing(
    tmp_path: Path,
) -> None:
    rig, wire = rig_of(tmp_path)
    wire.exited, wire.lags = True, True
    done = rig.rent(FRESH).delivery
    assert done is not None
    assert done.status is Delivered.FAILED
    assert sent(wire) == [*GONE_ALONE, ("DELETE", VOLUMES)]
