#!/usr/bin/env python3
# Check how unresolved creations and acknowledged deletes keep their own rules.
"""Real state left by production writes; listings and lookups are scripted."""

from typing import TYPE_CHECKING

import pytest
from destroy_support import site
from rent_preview_support import preview, reopened
from rental_later_recovery_support import interrupted
from returned_listing_support import showing
from returned_scene_support import scene_for
from state_fixtures import decided, viewed
from unrecorded_support import STRAY

from compute_ops.core.rent_returned import check_returned
from compute_ops.core.rent_types import RentResult
from compute_ops.core.state.delete_evidence import DeleteReport, Reply
from compute_ops.core.state.delete_intent import Consent
from compute_ops.core.state.deletion_types import DeleteBudget, Presence, TargetCheck
from compute_ops.core.state.deletions import Deletion
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_effects import Receipt
from compute_ops.core.state.operation_handoff import debit, settle
from compute_ops.core.state.operations import begin
from compute_ops.providers.base import provider_observation as obs
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound


def open_attempt(bound: Bound) -> tuple[str, str]:
    with viewed(bound.root) as db:
        row = db.execute(
            "SELECT attempt_id, label FROM attempt "
            "WHERE status IN ('unconfirmed', 'unclear')"
        ).fetchone()
    return row[0], row[1]


@pytest.mark.parametrize("stage", ["instance", "volume"])
def test_an_unresolved_creation_is_named_once_with_its_release(
    tmp_path: Path, stage: str
) -> None:
    bound = interrupted(tmp_path, stage)
    attempt, label = open_attempt(bound)
    scene = reopened(bound, obs.Inconclusive.LABELS_UNAVAILABLE)
    rows = [("88", label)] if stage == "instance" else []
    scene.listing.answers = [showing(*rows)]
    found = preview(scene)
    assert isinstance(found, RentResult)
    assert "unresolved" in found.detail
    assert "no current record" not in found.detail
    command = f"'compute-ops forget --rental-attempt {attempt}'"
    assert found.detail.count(command) == 1
    assert f"For the {stage} creation of attempt {attempt}" in found.detail
    assert ("checked the listed volumes" in found.detail) is (stage == "volume")


def test_an_acknowledged_delete_keeps_its_own_rule(tmp_path: Path) -> None:
    place = site(tmp_path)
    identity = ResourceId("vast", "88")
    target = TargetCheck(identity, ResourceKind.INSTANCE, Presence.LIVE)
    scene = scene_for(place, showing(("88", STRAY)))
    account = place.bound.account
    assert check_returned(scene.access, scene.listing, account).stops
    consent = Consent(target, DeleteBudget(1, 30), confirmed=True)
    with writer(place.bound.root) as owner:
        intent = begin(owner, decided(owner, account, 30), consent)
        assert isinstance(intent, Deletion)
        spent = debit(owner, decided(owner, account, 31), intent, target)
        reply = Receipt(spent, DeleteReport(Reply.DELETED))
        settle(owner, decided(owner, account, 32), reply)
    assert check_returned(scene.access, scene.listing, account).stops == ()
