#!/usr/bin/env python3
# Check returned instances whose evidence has been archived, and how it is read.
"""Archival uses the production transfer; no query may walk the archive."""

from typing import TYPE_CHECKING

import pytest
from destroy_support import site
from resource_fixtures import destroyed, live
from returned_adoption_checks import archived
from returned_adoption_support import deleted, forgotten, manual_record, release
from returned_scene_support import deleted_record, found
from state_fixtures import viewed

from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_disposal import dispose
from compute_ops.core.state.returned_history import Past
from compute_ops.core.state.returned_instances import has_released, returned_instances
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from destroy_support import Site


@pytest.mark.parametrize(
    ("leave", "past"),
    [(deleted, Past.REMOVED), (forgotten, Past.REMOVED), (release, Past.RELEASED)],
)
def test_an_archived_attempt_is_found_by_its_label(
    tmp_path: Path, leave: Callable[[Site], str], past: Past
) -> None:
    place = site(tmp_path)
    label = leave(place)
    archived(place)
    (item,) = found(place, ("55", label))
    assert (item.past, item.archived, item.accepted is None) == (past, True, False)


@pytest.mark.parametrize("leave", [deleted, forgotten])
def test_an_archived_id_is_still_recognised_without_its_label(
    tmp_path: Path, leave: Callable[[Site], str]
) -> None:
    place = site(tmp_path)
    leave(place)
    archived(place)
    (item,) = found(place, ("9", "renamed"))
    assert (item.past, item.attempt_id, item.accepted) == (Past.REMOVED, None, None)


@pytest.mark.parametrize("archive", [False, True])
def test_a_deleted_manual_record_returns(tmp_path: Path, *, archive: bool) -> None:
    place = site(tmp_path)
    label = deleted_record(place)
    if archive:
        archived(place)
    (item,) = found(place, ("9", label))
    assert item.past is (Past.REMOVED if archive else Past.DELETED)
    assert (item.attempt_id, item.accepted) == (None, None)


def test_no_query_walks_the_archive(tmp_path: Path) -> None:
    place = site(tmp_path)
    label = deleted(place)
    record = manual_record(place)
    destroyed(place.bound, live(record), 40)
    with writer(place.bound.root) as owner:
        dispose(owner, place.bound.account, record.target.identity, 50)
    archived(place)
    statements: list[str] = []
    listed = [(ResourceId("vast", "9"), "x"), (ResourceId("vast", "55"), label)]
    with viewed(place.bound.root) as db:
        db.set_trace_callback(statements.append)
        assert len(returned_instances(db, "vast", listed)) == 2
        has_released(db, "vast")
        db.set_trace_callback(None)
        plans = [
            row[3]
            for sql in statements
            for row in db.execute(f"EXPLAIN QUERY PLAN {sql}")
        ]
    assert any("history_attempt" in step for step in plans)
    assert not [s for s in plans if s.startswith("SCAN") and "history_" in s]
