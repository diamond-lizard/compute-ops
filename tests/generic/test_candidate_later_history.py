#!/usr/bin/env python3
# Check that later history of a candidate ID outranks its release, make pytest.
"""Destruction and adoption are production writes; only listings are scripted."""

from typing import TYPE_CHECKING

from destroy_support import site
from released_candidate_support import released_with
from rent_preview_support import preview
from resource_fixtures import destroyed
from returned_keeping_support import keep_as
from returned_listing_support import showing
from returned_scene_support import found, scene_for

from compute_ops.core.rent_preview import Preview
from compute_ops.core.rent_types import RentResult
from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_disposal import dispose
from compute_ops.core.state.returned_history import Past
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

REF = ResourceId("vast", "77")
OTHER = "compute_ops_" + "cd" * 16


def _destroy(place: Site) -> None:
    check = TargetCheck(REF, ResourceKind.INSTANCE, Presence.LIVE)
    destroyed(place.bound, check, 3000)


def _blocked(place: Site) -> str:
    result = preview(scene_for(place, showing(("77", None))))
    assert isinstance(result, RentResult)
    return result.detail


def test_a_destroyed_candidate_is_reported_as_deleted(tmp_path: Path) -> None:
    place = site(tmp_path)
    released_with(place.bound, "77")
    assert "only the unproven candidate" in _blocked(place)
    _destroy(place)
    assert isinstance(preview(scene_for(place, showing())), Preview)
    text = _blocked(place)
    assert "this state recorded it as deleted" in text
    assert "unproven candidate" not in text


def test_an_adopted_then_destroyed_candidate_is_reported_as_deleted(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    released_with(place.bound, "77")
    keep_as(place, "77", OTHER)
    assert found(place, ("77", OTHER)) == ()
    _destroy(place)
    with writer(place.bound.root) as owner:
        dispose(owner, place.bound.account, REF, 3100)
    (item,) = found(place, ("77", None))
    assert (item.past, item.candidate) == (Past.DELETED, False)
    assert "unproven candidate" not in _blocked(place)


def test_two_releases_with_one_candidate_name_one(tmp_path: Path) -> None:
    place = site(tmp_path)
    first = released_with(place.bound, "77")
    second = released_with(place.bound, "77")
    (item,) = found(place, ("77", None))
    assert item.candidate
    assert item.attempt_id in {first.attempt_id, second.attempt_id}
