#!/usr/bin/env python3
# Keep instances whose rentals made a volume, and list one under another ID.
"""Rentals are production writes; the listing and the operator are scripted."""

from typing import TYPE_CHECKING

from adoption_fixtures import Operator, named, run
from adoption_support import FakePort
from attempt_support import FRESH
from destroy_records import fresh_rental
from rental_fixtures import running
from report_issue_support import delete_in_flight
from resource_fixtures import absent, live
from returned_adoption_checks import rows
from returned_adoption_support import delete_asked
from state_fixtures import viewed

from compute_ops.core.state.attempts import mark_unclear
from compute_ops.core.state.locks import writer
from compute_ops.core.state.release_evidence import ReleaseReason, Settlement
from compute_ops.core.state.resources import recorded
from compute_ops.core.state.settlement import release_attempt
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from destroy_support import Site

    from compute_ops.core.adoption_types import AdoptionResult
    from compute_ops.core.state.resources import Resource

_RENTALS = "SELECT cleanup_policy, volume_cleanup FROM rental"


def keep_as(
    place: Site, native: str, label: str, operator: Operator | None = None
) -> AdoptionResult:
    """Adopt the instance listed under this ID with this label."""
    port = FakePort({(ResourceKind.INSTANCE, native): label})
    ask = (Operator() if operator is None else operator).confirmation()
    return run(place, port, named(ResourceKind.INSTANCE, native), ask)


def released_with_volume(place: Site, candidate: str | None = None) -> str:
    """Release an unclear instance attempt whose rental's volume "11" exists."""
    with running(place.bound, FRESH) as ex:
        ex.confirm("11")
        ex.dispatch_instance()
        ex.unclear()
        sent = ex.attempt
        with ex.step() as db:
            mark_unclear(db, place.bound.account, sent.attempt_id, ex.now, candidate)
        kind, label = sent.quote.kind, sent.label
        answer = Settlement(
            sent.attempt_id,
            kind,
            label,
            negative=True,
            decision=ReleaseReason.SETTLEMENT,
        )
        with ex.step() as db:
            release_attempt(db, place.bound.account, answer, 9)
    return label


def cleanups(place: Site) -> list[tuple[object, ...]]:
    """Return every current rental's automatic cleanup duties."""
    return rows(place, _RENTALS)


def owed_confirmed(place: Site) -> str:
    """Leave a gone instance whose rental still has volume "11" to delete."""
    _, machine = fresh_rental(place)
    absent(place.bound, live(machine), 20)
    return machine.target.label


def _volume(place: Site) -> Resource:
    with viewed(place.bound.root) as db:
        found = recorded(db, ResourceId("vast", "11"), ResourceKind.VOLUME)
    assert found is not None
    return found


def ask_volume_delete(place: Site) -> None:
    """Open an explicit deletion of volume "11" which was never sent."""
    delete_asked(place, _volume(place))


def send_volume_delete(place: Site) -> None:
    """Interrupt an explicit deletion of volume "11" with its try in flight."""
    found = _volume(place)
    bound = place.bound
    with writer(bound.root) as owner:
        delete_in_flight(owner, bound, found)
