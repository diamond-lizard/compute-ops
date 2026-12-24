#!/usr/bin/env python3
# Check that a returned instance stops a rental before consent and again under lock.
"""Real state and writer; the listing is scripted and delivery fails if reached."""

from typing import TYPE_CHECKING

import pytest
from destroy_support import site_from_bound
from rent_preview_support import preview
from returned_adoption_support import release
from returned_listing_support import FAILED, PARTIAL, showing
from returned_scene_support import deleted_record, scene_for
from test_rent_admission import Talk, run
from vast_rental_adapter_support import Rig
from vast_rental_wire_support import RUNNING

from compute_ops.core.rent_types import RentResult, Status
from compute_ops.core.state.snapshots import local_evidence

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site
    from returned_listing_support import Answer


def test_a_return_stops_the_rental_before_any_quote(installed_site: Site) -> None:
    label = deleted_record(installed_site)
    scene = scene_for(installed_site, showing(("9", label)))
    before = local_evidence(scene.access.root).observed
    found = preview(scene)
    assert isinstance(found, RentResult)
    assert found.status is Status.BLOCKED
    for phrase in (
        f"vast:9 (label {label})",
        "recorded it as deleted",
        "may be billing",
        "current rate unknown",
        "accepted rate unknown",
        "'compute-ops destroy-instance vast:9'",
        "'compute-ops adopt --instance vast:9'",
    ):
        assert phrase in found.detail
    assert (scene.market.calls, scene.listing.reads) == (["access"], 1)
    assert local_evidence(scene.access.root).observed == before


def test_a_return_while_the_question_is_open_sends_nothing(
    installed_site: Site,
) -> None:
    label = deleted_record(installed_site)
    scene = scene_for(installed_site, showing(), showing(("9", label)))
    before = local_evidence(scene.access.root).observed
    talk = Talk(scene)
    result = run(talk)
    assert result.status is Status.BLOCKED
    assert "destroy-instance vast:9" in result.detail
    assert (talk.sends, talk.asked) == ([], [("consent", False)])
    assert scene.listing.reads == 2
    assert local_evidence(scene.access.root).observed == before


@pytest.mark.parametrize("answer", [FAILED, PARTIAL], ids=["failed", "partial"])
@pytest.mark.parametrize("earlier", [0, 1], ids=["first", "locked"])
def test_an_unreadable_listing_rents_nothing(
    installed_site: Site, answer: Answer, earlier: int
) -> None:
    scene = scene_for(installed_site, *[showing()] * earlier, answer)
    before = local_evidence(scene.access.root).observed
    talk = Talk(scene)
    result = run(talk)
    assert result.status is Status.BLOCKED
    assert "could not be read completely" in result.detail
    assert (talk.sends, len(talk.asked)) == ([], earlier)
    assert local_evidence(scene.access.root).observed == before


def test_a_released_instance_which_turned_up_blocks(installed_site: Site) -> None:
    label = release(installed_site)
    found = preview(scene_for(installed_site, showing(("88", label))))
    assert isinstance(found, RentResult)
    assert found.status is Status.BLOCKED
    assert "released the rental attempt" in found.detail
    assert "accepted rate 0.012345678901234567890123456789 USD/hour" in found.detail


def test_the_vast_rental_reads_its_listing_and_sends_nothing(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    label = deleted_record(site_from_bound(rig.bound))
    rig.wire.record = {**RUNNING, "id": 9, "label": label}
    result = rig.rent()
    assert result.status is Status.BLOCKED
    assert "destroy-instance vast:9" in result.detail
    assert rig.wire.sent("PUT") == rig.wire.sent("DELETE") == []
