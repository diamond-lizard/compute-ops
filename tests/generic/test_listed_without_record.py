#!/usr/bin/env python3
# Check how the next rental shows listed instances without a record, make pytest.
"""Real state and writer; the listing and the answers are scripted."""

from dataclasses import replace
from decimal import Decimal
from typing import TYPE_CHECKING

from destroy_support import site
from rent_preview_support import preview
from report_issue_support import seen_instance
from returned_adoption_support import manual_record
from returned_listing_support import showing
from returned_scene_support import scene_for
from test_rent_admission import Talk, run

from compute_ops.core.rent_preview import Preview
from compute_ops.core.rent_types import Status
from compute_ops.core.reports.inventory_types import InventoryBatch
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_rates import PublishedRate

if TYPE_CHECKING:
    from pathlib import Path

    from returned_listing_support import Answer


def noted(place_answer: Answer, folder: Path) -> str:
    """Require a preview over this listing to go on; return its one note."""
    found = preview(scene_for(site(folder), place_answer))
    assert isinstance(found, Preview)
    (note,) = found.notes
    return note


def test_each_has_its_id_label_and_rate_and_a_record_is_not_listed(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    recorded = manual_record(place).target.label
    rate = PublishedRate(amount=Decimal("0.4"), currency="USD", unit="hour")
    priced = replace(seen_instance("70", "someone_else"), compute_rate=rate)
    rows = (seen_instance("9", recorded), priced, seen_instance("71", None))
    found = preview(scene_for(place, InventoryBatch(rows, complete=True)))
    assert isinstance(found, Preview)
    (note,) = found.notes
    assert note.splitlines()[1:-1] == [
        "  vast:70 (label someone_else): current rate 0.4 USD/hour",
        "  vast:71 (no label): current rate unknown",
    ]
    assert "One of them may be the instance of an earlier unclear request" in note
    assert "provider's console first" in note
    assert "released rental attempt" not in note
    assert found.shown == {ResourceId("vast", "70"), ResourceId("vast", "71")}


def test_a_label_cannot_break_the_lines(tmp_path: Path) -> None:
    note = noted(showing(("88", "a\nvast:1\r\x1b[2J\u2028b")), tmp_path)
    assert len(note.splitlines()) == 3
    assert "(label a\\nvast:1\\r\\x1b[2J\\u2028b): current rate unknown" in note


def test_one_appearing_while_the_question_is_open_is_stale(tmp_path: Path) -> None:
    scene = scene_for(site(tmp_path), showing(), showing(("88", "x")))
    talk = Talk(scene)
    result = run(talk)
    assert result.status is Status.STALE
    assert "also shows vast:88 without a local record" in result.detail
    assert (talk.sends, talk.asked) == ([], [("consent", False)])
    assert scene.listing.reads == 2
