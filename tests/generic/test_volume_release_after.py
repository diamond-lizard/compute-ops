#!/usr/bin/env python3
# Check what a released volume creation no longer blocks, with make pytest.
"""Real rentals leave the attempt; the release then lifts the stop it caused."""

from typing import TYPE_CHECKING

from rent_preview_support import preview, reopened
from rental_later_recovery_support import interrupted
from report_inventory_rows import batch
from report_inventory_support import Script
from report_issue_support import issues_for, seen_volume, shape
from state_fixtures import viewed
from state_support import ACCOUNT
from volume_release_support import Trial, listing

from compute_ops.core.rent_preview import Preview
from compute_ops.core.rent_types import RentResult, Status
from compute_ops.core.reports.issues import IssueType
from compute_ops.core.state.attempts import read_attempt
from compute_ops.core.state.unresolved_attempts import unresolved
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.provider_observation import Inconclusive

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound


def held(bound: Bound) -> Trial:
    """Name the one unresolved volume attempt which a crashed rental left."""
    with viewed(bound.root) as db:
        (attempt_id,) = unresolved(db)
        return Trial(bound, read_attempt(db, attempt_id))


def test_a_release_lifts_the_stop_on_the_next_rental(tmp_path: Path) -> None:
    bound = interrupted(tmp_path, "volume")
    found = held(bound)
    attempt = found.attempt.attempt_id
    before = preview(reopened(bound, Inconclusive.INCOMPLETE_INVENTORY))
    assert isinstance(before, RentResult)
    assert before.status is Status.BLOCKED
    command = f"'compute-ops forget --rental-attempt {attempt}'"
    assert f"{command} releases it after you have checked" in before.detail
    found.release(listing(), listing())
    after = preview(reopened(bound, Inconclusive.INCOMPLETE_INVENTORY))
    assert isinstance(after, Preview), after


def test_a_later_volume_with_the_label_is_a_late_resource(tmp_path: Path) -> None:
    found = held(interrupted(tmp_path, "volume"))
    found.release(listing(), listing())
    label = found.attempt.label
    script = Script("vast", ACCOUNT, batch(), batch(seen_volume("5", label)))
    issues = issues_for(found.bound.root, script)
    volume = ResourceId("vast", "5")
    assert shape(issues) == [(IssueType.LATE_RESOURCE, ResourceKind.VOLUME, volume)]
    assert issues[0].attempt_id == found.attempt.attempt_id
