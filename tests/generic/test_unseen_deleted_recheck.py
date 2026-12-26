#!/usr/bin/env python3
# Check a second deletion's recheck of an acknowledged never shown instance.
"""Real state only: the recheck is settled with the proof a test names."""

from typing import TYPE_CHECKING

import pytest
from acknowledged_support import ABSENT
from destroy_ledger import deletions
from key_sight_support import SEES, UNSHOWN, sighted_as
from port_support import at
from sighting_support import unseen
from unseen_deleted_support import unconfirmed

from compute_ops.core.state.delete_intent import Consent
from compute_ops.core.state.deletion_types import DeleteBudget, TargetCheck
from compute_ops.core.state.deletions import Deletion
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_effects import Recheck
from compute_ops.core.state.operation_handoff import settle
from compute_ops.core.state.operation_write import Decision
from compute_ops.core.state.operations import begin
from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    ("sighted", "pending", "outcomes"),
    [
        (UNSHOWN, ["9"], {"exhausted", "pending"}),
        (SEES, [], {"deleted"}),
    ],
    ids=["unproven key", "sighted key"],
)
def test_only_a_sighted_proof_settles_it(
    tmp_path: Path, pending: list[str], outcomes: set[str], *, sighted: bool
) -> None:
    place = unconfirmed(tmp_path)
    proof = sighted_as(place.bound, sighted)
    gone = TargetCheck(at("9").identity, at("9").kind, ABSENT)
    consent = Consent(gone, DeleteBudget(2, 5), confirmed=True)
    with writer(place.access.root) as owner:
        first = Decision(local_evidence(owner.root).observed, proof, 5000)
        intent = begin(owner, first, consent)
        assert isinstance(intent, Deletion)
        second = Decision(local_evidence(owner.root).observed, proof, 5001)
        settle(owner, second, Recheck(intent.delete_id, gone))
    assert unseen(place.access.root) == pending
    assert {outcome for _, _, outcome in deletions(place)} == outcomes
