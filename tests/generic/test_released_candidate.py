#!/usr/bin/env python3
# Check that a released candidate stops rentals under any label, with make pytest.
"""Real state and writer; the provider listing and the operator are scripted."""

from typing import TYPE_CHECKING

import pytest
from candidate_release_support import NONE, with_candidate
from destroy_support import site, site_from_bound
from released_candidate_support import (
    end_rental,
    release_rows,
    released_with,
    three_releases,
)
from rent_preview_support import preview
from returned_adoption_checks import archived
from returned_listing_support import showing
from returned_scene_support import found, scene_for
from settle_attempt_support import FakeLookup, Operator, access_to
from settle_run_support import run
from sighting_restore_support import backup, restore_over
from state_fixtures import viewed

from compute_ops.core.recovery.install_published import Installed
from compute_ops.core.rent_types import RentResult, Status
from compute_ops.core.state.returned_history import Past
from compute_ops.core.state.returned_instances import returned_instances
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("archive", [False, True])
@pytest.mark.parametrize("label", [None, "renamed"])
def test_a_forgotten_attempts_candidate_is_returned_under_any_label(
    tmp_path: Path, label: str | None, *, archive: bool
) -> None:
    bound, attempt = with_candidate(tmp_path)
    access, _ = access_to(bound)
    lookup = FakeLookup([NONE])
    run(access, lookup, attempt.attempt_id, Operator().confirmation())
    place = site_from_bound(bound)
    if archive:
        end_rental(bound, attempt)
        archived(place)
    (item,) = found(place, ("77", label))
    assert (item.past, item.candidate, item.archived) == (Past.RELEASED, True, archive)
    assert (item.attempt_id, item.expected) == (attempt.attempt_id, attempt.label)
    assert found(place, ("78", label)) == ()
    blocked = preview(scene_for(place, showing(("77", label))))
    assert isinstance(blocked, RentResult)
    assert blocked.status is Status.BLOCKED
    assert "only the unproven candidate" in blocked.detail
    assert "'compute-ops destroy-instance vast:77'" in blocked.detail
    assert f"restore its tool label {attempt.label}" in blocked.detail


def test_a_backup_restores_each_candidate(tmp_path: Path) -> None:
    place, expected = three_releases(tmp_path)
    saved = backup(place)
    assert isinstance(restore_over(tmp_path, place, saved), Installed)
    assert release_rows(place.bound.root) == expected
    assert [item.candidate for item in found(place, ("77", None))] == [True]


def test_both_candidate_lookups_use_an_index(tmp_path: Path) -> None:
    place = site(tmp_path)
    released_with(place.bound, "77")
    archived(place)
    statements: list[str] = []
    with viewed(place.bound.root) as db:
        db.set_trace_callback(statements.append)
        assert returned_instances(db, "vast", [(ResourceId("vast", "77"), None)])
        db.set_trace_callback(None)
        plans = [
            row[3]
            for sql in statements
            for row in db.execute(f"EXPLAIN QUERY PLAN {sql}")
        ]
    assert any("INDEX released_candidate" in step for step in plans)
    assert any("INDEX archived_result" in step for step in plans)
    assert not [s for s in plans if s.startswith("SCAN") and "history_" in s]
    assert release_rows(place.bound.root)[0][1] == "77"
