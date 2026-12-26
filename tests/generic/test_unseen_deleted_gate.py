#!/usr/bin/env python3
# Check the state's last refusal to settle an instance never shown.
"""Real state with and without an acknowledged delete; no provider at all."""

from typing import TYPE_CHECKING

import pytest
from acknowledged_support import ABSENT
from destroy_records import instance
from destroy_support import site
from key_sight_support import SEES, UNSHOWN, sighted_as
from port_support import at
from restore_preflight_support import active_database, damage
from sighting_support import unseen
from state_fixtures import viewed
from unseen_deleted_support import unconfirmed

from compute_ops.core.state.deletion_types import DeleteOutcome, TargetCheck
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_effects import Absence
from compute_ops.core.state.operation_handoff import settle
from compute_ops.core.state.operation_write import Decision
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.core.state.unseen_settlement import require_settleable

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

GONE_CHECK = TargetCheck(at("9").identity, at("9").kind, ABSENT)


def asked(place: Site, outcome: DeleteOutcome, *, sighted: bool) -> object:
    """Put one settlement to the gate against the current state."""
    with viewed(place.access.root) as db:
        return require_settleable(db, GONE_CHECK, outcome, sighted=sighted)


@pytest.mark.parametrize(
    ("outcome", "sighted"),
    [(DeleteOutcome.GONE, SEES), (DeleteOutcome.DELETED, UNSHOWN)],
)
def test_an_acknowledged_one_is_neither_gone_nor_deleted_blindly(
    tmp_path: Path, outcome: DeleteOutcome, *, sighted: bool
) -> None:
    place = unconfirmed(tmp_path)
    with pytest.raises(StateError, match="never shown"):
        asked(place, outcome, sighted=sighted)


def test_an_unacknowledged_one_is_not_taken_as_deleted(tmp_path: Path) -> None:
    place = site(tmp_path)
    instance(place, unseen=True)
    with pytest.raises(StateError, match="never shown"):
        asked(place, DeleteOutcome.DELETED, sighted=SEES)


def test_an_acknowledged_one_may_be_settled_as_deleted(tmp_path: Path) -> None:
    place = unconfirmed(tmp_path)
    assert asked(place, DeleteOutcome.DELETED, sighted=SEES) is None


def test_a_record_which_does_not_fit_is_refused(tmp_path: Path) -> None:
    place = unconfirmed(tmp_path)
    statement = "UPDATE resource SET native_id = '8'"
    damage(active_database(place.access.root), statement)
    with pytest.raises(StateError, match="never shown"):
        asked(place, DeleteOutcome.DELETED, sighted=SEES)


def test_the_settling_proof_must_see_every_instance(tmp_path: Path) -> None:
    place = unconfirmed(tmp_path)
    proof = sighted_as(place.bound, UNSHOWN)
    with writer(place.access.root) as owner:
        choice = Decision(local_evidence(owner.root).observed, proof, 5)
        with pytest.raises(StateError, match="never shown"):
            settle(owner, choice, Absence(GONE_CHECK))
    assert unseen(place.access.root) == ["9"]
