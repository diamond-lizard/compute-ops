#!/usr/bin/env python3
# Check failed-rental cleanup waits for the listing to omit the instance.
"""The fresh volume is kept until then, on real state, with make pytest."""

from typing import TYPE_CHECKING

import pytest
import rental_charge_support as rc
from acknowledged_support import ABSENT, ACK, LIVE, UNKNOWN, Listings
from create_attempt_support import Lookup, exact
from destroy_ledger import recorded
from destroy_support import site_from_bound
from port_script_support import Unlisted
from rental_recovery_support import drive, failed, original, resumed, tries

from compute_ops.core.destroy_resume_results import Resolved, Status
from compute_ops.core.rental_cleanup import cleanup_rental

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

    from compute_ops.core.state.deletion_types import Presence

MACHINE, DISK = ("instance", "4242"), ("volume", "11")


def port_of(*listings: Presence) -> Listings:
    """Acknowledge both deletes and script the instance listings."""
    kept = Unlisted(lingers=True)
    return Listings([LIVE], [ACK, ACK], gone=kept, listings=list(listings))


@pytest.mark.parametrize(
    ("presence", "status", "said"),
    [
        (LIVE, Status.ACKNOWLEDGED, "still listed"),
        (UNKNOWN, Status.UNKNOWN, "existence is unknown"),
    ],
)
def test_the_volume_is_kept_while_the_instance_is_not_gone(
    installed_bound: Bound, presence: Presence, status: Status, said: str
) -> None:
    port, lookup = port_of(presence), Lookup([exact("4242")])
    with failed(installed_bound) as run:
        result, naps = drive(run, installed_bound, lookup, port, original(run))
    assert (port.sends, port.reads, naps) == ([MACHINE], 7, [2, 3, 5, 10, 20, 20, 30])
    machine = result.results[0]
    assert machine.status is status
    assert said in machine.detail
    assert any("is kept: instance" in r.detail for r in result.resources)
    command = "compute-ops destroy-instance vast:4242"
    assert command in machine.detail
    assert [kind for kind, _, _ in tries(installed_bound)] == ["instance"]


def test_the_volume_goes_once_a_listing_omits_the_instance(
    installed_bound: Bound,
) -> None:
    port, lookup = port_of(LIVE, ABSENT), Lookup([exact("4242")])
    with failed(installed_bound) as run:
        result, naps = drive(run, installed_bound, lookup, port, original(run))
    assert (port.sends, port.reads, naps) == ([MACHINE, DISK], 2, [2, 3])
    assert [r.status for r in result.results] == [Status.DELETED] * 2


def stop(_: float) -> None:
    """Stop the process at the first wait."""
    raise KeyboardInterrupt


def killed(bound: Bound, port: Listings) -> None:
    """Run one cleanup which dies waiting for the listing."""
    with failed(bound) as run:
        resolved = Resolved(port, bound.account)
        lookup = Lookup([exact("4242")])
        cleanup_rental(run, lookup, resolved, stop, original=original(run))


def test_an_interrupted_cleanup_never_resends_and_later_frees_the_volume(
    installed_bound: Bound,
) -> None:
    port = port_of(LIVE)
    with pytest.raises(KeyboardInterrupt):
        killed(installed_bound, port)
    assert port.sends == [MACHINE]
    place, later = site_from_bound(installed_bound), port_of(ABSENT)
    rc.assessed(place, rc.resolving(place, later))
    assert later.sends == []
    assert recorded(place) == (DISK,)
    with resumed(installed_bound) as run:
        drive(run, installed_bound, Lookup([exact("4242")]), later)
    assert later.sends == [DISK]
    assert recorded(place) == ()
