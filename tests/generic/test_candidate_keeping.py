#!/usr/bin/env python3
# Check keeping a released candidate under another label, with make pytest.
"""Its rental's new volume is kept; only the listing and operator are scripted."""

from dataclasses import replace
from typing import TYPE_CHECKING

from adoption_fixtures import Operator
from attempt_support import INSTANCE, POLICY
from candidate_claim_support import archive_operation, stored
from create_attempt_support import Lookup
from destroy_answers import EMPTY
from destroy_resume_support import KindPort
from destroy_support import site
from forget_support import answered, forget
from rental_charge_support import assessed, resolving
from rental_fixtures import Execution, offer
from rental_later_recovery_support import recover
from returned_adoption_checks import rows
from returned_keeping_support import (
    ask_volume_delete,
    cleanups,
    keep_as,
    released_with_volume,
)
from state_fixtures import committed, decided, viewed

from compute_ops.core.state.adoption_past import kept_volumes
from compute_ops.core.state.attempts import Attempt
from compute_ops.core.state.candidates import released_candidates
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.exposure import ExposureReview
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operations import RentalStart, begin
from compute_ops.core.state.resources import Target
from compute_ops.core.state.sightings import record_sighting
from compute_ops.providers.base import provider_observation as obs
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

OTHER = "compute_ops_" + "cd" * 16
VOLUME = ResourceId("vast", "11")


def _archived_owner(place: Site) -> None:
    """Confirm a later rental as 77, acknowledging volume 11; forget and archive it."""
    bound = place.bound
    charges = assessed(place, resolving(place, KindPort([Presence.UNKNOWN])))
    review = ExposureReview(charges.scope, charges.scope, charges.others)
    with writer(bound.root) as held:
        ask = replace(offer(bound.root, INSTANCE), exposure=review)
        choice = decided(held, bound.account, 1)
        attempt = begin(held, choice, RentalStart(POLICY, ask))
        assert isinstance(attempt, Attempt)
        machine = Execution(held, bound, attempt, 1).confirm("77").target
    with writer(bound.root) as owner, committed(owner, bound.account) as db:
        record_sighting(db, machine.identity, machine.kind, 7)
    forget(place, ResourceKind.INSTANCE, 77, EMPTY, EMPTY, confirmation=answered())
    archive_operation(bound.root, stored(bound.root, attempt.attempt_id).op_id)


def test_keeping_a_candidate_keeps_its_rentals_volume(tmp_path: Path) -> None:
    place, operator = site(tmp_path), Operator()
    released_with_volume(place, "77")
    ask_volume_delete(place)
    done = keep_as(place, "77", OTHER, operator)
    text = operator.shown.getvalue()
    assert "is the unproven candidate of a released rental attempt" in text
    assert "Volume vast:11 of its rental is kept: it keeps billing" in text
    assert "An unfinished deletion of volume vast:11 is cancelled" in text
    assert done.volumes == (VOLUME,)
    assert cleanups(place) == [("settled", "settled")]
    sql = "SELECT retired_at IS NOT NULL FROM deletion WHERE kind = 'volume'"
    assert rows(place, sql) == [(1,)]
    found, port = recover(place.bound, Lookup([obs.CompleteNegative()]))
    assert (found.handled, port.looked) == ((), [])


def test_a_candidate_owned_elsewhere_keeps_no_volume(tmp_path: Path) -> None:
    place = site(tmp_path)
    released_with_volume(place, "77")
    target = Target(ResourceId("vast", "77"), ResourceKind.INSTANCE, OTHER)
    with viewed(place.bound.root) as db:
        assert kept_volumes(db, target) == (VOLUME,)
    _archived_owner(place)
    with viewed(place.bound.root) as db:
        assert kept_volumes(db, target) == ()
        assert list(released_candidates(db, "vast", "instance", "77")) == []
