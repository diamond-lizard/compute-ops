#!/usr/bin/env python3
# Check that a tool-labelled instance without a record stops a rental.
"""Real state and writer; only the listing and the answers are scripted."""

from typing import TYPE_CHECKING

import pytest
from rent_preview_support import preview, survivor
from returned_listing_support import showing
from returned_scene_support import scene_for
from test_rent_admission import Talk, run
from unrecorded_support import STRAY, blocked

from compute_ops.core.rent_preview import Preview
from compute_ops.core.rent_types import Status
from compute_ops.core.state.snapshots import local_evidence

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site


def test_it_is_named_with_its_cost_and_both_ways_out(installed_site: Site) -> None:
    before = local_evidence(installed_site.bound.root).observed
    text = blocked(installed_site, ("88", STRAY))
    for phrase in (
        f"vast:88 (label {STRAY})",
        "may be billing: current rate unknown",
        "may belong to another state directory",
        "not deleted automatically",
        "'compute-ops destroy-instance vast:88'",
        "keep it with 'compute-ops adopt --instance vast:88'",
    ):
        assert phrase in text
    assert local_evidence(installed_site.bound.root).observed == before


def test_one_appearing_while_the_question_is_open_sends_nothing(
    installed_site: Site,
) -> None:
    scene = scene_for(installed_site, showing(), showing(("88", STRAY)))
    talk = Talk(scene)
    result = run(talk)
    assert result.status is Status.BLOCKED
    assert "destroy-instance vast:88" in result.detail
    assert (talk.sends, talk.asked) == ([], [("consent", False)])
    assert scene.listing.reads == 2


def test_neither_yes_nor_outstanding_charges_waive_it(installed_site: Site) -> None:
    scene = survivor(installed_site)
    scene.listing.answers = [showing(("88", STRAY))]
    talk = Talk(scene)
    result = run(talk, advance=True)
    assert result.status is Status.BLOCKED
    assert (talk.sends, talk.asked) == ([], [])


@pytest.mark.parametrize(
    "label",
    ["someone_else", f"other_tool_{'ab' * 16}", "compute_ops_abc", None],
    ids=["foreign", "prefix", "incomplete", "unlabelled"],
)
def test_other_instances_do_not_stop(installed_site: Site, label: str | None) -> None:
    found = preview(scene_for(installed_site, showing(("88", label))))
    assert isinstance(found, Preview)
    (note,) = found.notes
    shown = "no label" if label is None else f"label {label}"
    assert f"vast:88 ({shown}): current rate unknown" in note
