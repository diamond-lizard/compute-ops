#!/usr/bin/env python3
# Check nothing resends after a saved acknowledgement, with make pytest.
"""Interrupted or unconfirmed, only a new listing or new consent goes further."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
import rental_charge_support as rc
from acknowledged_support import ABSENT, LIVE, SEND, UNKNOWN, acknowledging, saved
from destroy_ledger import deletions, recorded
from destroy_resume_support import KindPort, resume, strand
from port_support import at
from resource_fixtures import adopted
from shown_support import shown

from compute_ops.core.destroy_resume_results import Status
from compute_ops.core.destroy_run import destroy
from compute_ops.core.rental_charge_choice import describe
from compute_ops.providers.base.identity import ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

    from compute_ops.core.state.deletion_types import Presence

KEPT = [("exhausted", "deleted", 3)]


def interrupted(place: Site, during: str) -> None:
    """Acknowledge a delete, then stop at the first wait or the first read."""
    adopted(place.bound, "9", ResourceKind.INSTANCE)
    stop = KeyboardInterrupt()

    def nap(_: float) -> None:
        if during == "wait":
            raise stop

    port = acknowledging(stop if during == "read" else LIVE)
    plan = replace(place.plan(3), sleep=nap)
    with pytest.raises(KeyboardInterrupt):
        destroy(port, place.access, at(), shown(place), plan)
    assert (port.sends, saved(place)) == ([SEND], KEPT)


@pytest.mark.parametrize("during", ["wait", "read"])
@pytest.mark.parametrize(("presence", "left"), [(ABSENT, 0), (LIVE, 1), (UNKNOWN, 1)])
def test_the_check_before_a_rental_only_looks(
    installed_site: Site, during: str, presence: Presence, left: int
) -> None:
    place = installed_site
    interrupted(place, during)
    assert resume(place, KindPort([LIVE])) == ()
    port = KindPort([presence])
    found = rc.assessed(place, rc.resolving(place, port))
    seen = [item.presence for item in found.items]
    assert (port.sends, seen) == ([], [presence] * left)
    if left:
        assert "deletion acknowledged" in describe(found, "compute-ops")
        assert saved(place) == KEPT
    else:
        assert deletions(place) == (("instance", "9", "deleted"),)
        assert recorded(place) == ()


@pytest.mark.parametrize("during", ["wait", "read"])
def test_an_explicit_destroy_of_an_absent_one_sends_nothing(
    installed_site: Site, during: str
) -> None:
    place = installed_site
    interrupted(place, during)
    preview = shown(place)
    assert preview.read is not None
    assert preview.read.acknowledged
    port = KindPort([ABSENT])
    closing = replace(preview, absent=True, acknowledged=True)
    destroy(port, place.access, at(), closing, place.plan())
    assert (port.sends, deletions(place)) == ([], (("instance", "9", "deleted"),))
    assert recorded(place) == ()


@pytest.mark.parametrize(
    ("presence", "status"),
    [(LIVE, Status.ACKNOWLEDGED), (UNKNOWN, Status.UNKNOWN)],
)
def test_a_resumed_deletion_reports_what_the_listings_showed(
    installed_site: Site, presence: Presence, status: Status
) -> None:
    place = installed_site
    strand(place, at(), tries=3)
    port = acknowledging(presence)
    port.listings.insert(0, LIVE)
    (done,) = resume(place, port)
    assert (done.status, port.sends, port.reads) == (status, [SEND], 4)
    assert "tries remain" not in done.detail
    assert resume(place, port) == ()
