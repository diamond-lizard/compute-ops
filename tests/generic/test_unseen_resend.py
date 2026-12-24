#!/usr/bin/env python3
# Check a failed rental whose instance delete was charged but never left.
"""A real delivery on real state; readiness and the provider port are scripted."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from attempt_support import INSTANCE, POLICY
from destroy_resume_support import KindPort
from forget_support import agreed
from port_script_support import Before
from port_support import at
from rent_delivery_support import Site, plan_of, ports_of
from rental_recovery_support import resumed
from shown_support import shown
from sighting_support import unseen
from state_fixtures import viewed
from test_rent_delivery import go
from test_unseen_cleanup import DISK, MACHINE, Hidden, never_ready

from compute_ops.core.deletion_port import Sent
from compute_ops.core.destroy_gone import TargetGoneError
from compute_ops.core.destroy_resume_results import Resolved
from compute_ops.core.destroy_run import Plan, destroy
from compute_ops.core.rental_charge_review import Request, assess
from compute_ops.core.rental_cleanup import cleanup_rental
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.locks import writer

if TYPE_CHECKING:
    from pathlib import Path

PENDING = (("instance", "4242", "pending"),)


def nap(_: float) -> None:
    """Never really pause between tries."""


def deletions(place: Site) -> tuple[tuple[str, str, str], ...]:
    """List the kind, native ID and outcome of every deletion instruction."""
    with viewed(place.access.root) as db:
        rows = db.execute("SELECT kind, native_id, outcome FROM deletion ORDER BY 1")
        return tuple((row[0], row[1], row[2]) for row in rows)


def interrupted(tmp_path: Path, *, sighted: bool) -> Site:
    """Fail a rental whose first instance delete dies before it is sent."""
    port = Hidden([Presence.ABSENT], [Before(KeyboardInterrupt())])
    place = Site(parent=tmp_path, port=port)
    ports = replace(ports_of(place), target=never_ready(sighted=sighted))
    with pytest.raises(KeyboardInterrupt):
        go(place, plan_of(place), ports)
    assert deletions(place) == PENDING
    return place


@pytest.mark.parametrize(
    ("sighted", "sends"), [(True, [MACHINE, DISK]), (False, [MACHINE])]
)
def test_a_resumed_cleanup_sends_the_delete_that_never_left(
    tmp_path: Path, sends: list[tuple[str, str]], *, sighted: bool
) -> None:
    place = interrupted(tmp_path, sighted=sighted)
    port = Hidden([Presence.ABSENT], [Sent(Reply.DELETED)] * 2)
    with resumed(place.bound) as run:
        cleanup_rental(run, place.lookup, Resolved(port, place.bound.account), nap)
    assert port.sends == sends
    assert unseen(place.access.root) == ([] if sighted else ["4242"])


def test_the_charge_assessment_leaves_an_unsent_delete_open(tmp_path: Path) -> None:
    place = interrupted(tmp_path, sighted=True)
    port = Hidden([Presence.ABSENT])
    found = {"vast": Resolved(port, place.bound.account)}
    request = Request(place.access, found.get, POLICY, INSTANCE, None)
    with writer(place.access.root) as owner:
        assess(owner, request)
    assert (deletions(place), port.sends) == (PENDING, [])


def test_closing_it_by_hand_really_closes_it_without_a_send(tmp_path: Path) -> None:
    place = interrupted(tmp_path, sighted=True)
    preview = replace(shown(place, vast_id=4242), absent=True)
    port = KindPort([Presence.ABSENT])
    plan = Plan(agreed(), None, nap)
    with pytest.raises(TargetGoneError):
        destroy(port, place.access, at("4242"), preview, plan)
    assert port.sends == []
    assert deletions(place) == (("instance", "4242", "gone"),)
