#!/usr/bin/env python3
# Check what does not stop a rental: kept, current, foreign and destroyed instances.
"""Real state and writer; only the listing is scripted."""

from typing import TYPE_CHECKING

from rent_preview_support import preview
from resource_fixtures import destroyed, live
from returned_adoption_support import (
    delete_asked,
    manual_record,
    release,
    vanished,
)
from returned_listing_support import showing
from returned_scene_support import deleted_record, scene_for

from compute_ops.core.rent_preview import Preview
from compute_ops.core.rent_preview_text import preview_text
from compute_ops.core.rent_types import RentResult, Status
from compute_ops.providers.base.verified_account import (
    RESTRICTED_KEY_WARNING,
    UNSEEN_INSTANCES_WARNING,
)

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site


def test_healthy_foreign_and_unlabelled_instances_do_not_block(
    installed_site: Site,
) -> None:
    label = manual_record(installed_site).target.label
    rows = (("9", label), ("70", "someone_else"), ("71", None))
    found = preview(scene_for(installed_site, showing(*rows)))
    assert isinstance(found, Preview)
    (note,) = found.notes
    assert "vast:70 (label someone_else)" in note
    assert "vast:71 (no label)" in note
    assert "vast:9 " not in note
    assert "released rental attempt" not in note


def test_a_new_record_after_deletion_does_not_block(installed_site: Site) -> None:
    deleted_record(installed_site)
    label = manual_record(installed_site).target.label
    found = preview(scene_for(installed_site, showing(("9", label))))
    assert isinstance(found, Preview)


def test_an_explicit_destroy_ends_the_block(installed_site: Site) -> None:
    record = manual_record(installed_site)
    delete_asked(installed_site, record)
    vanished(installed_site, record)
    listed = showing(("9", record.target.label))
    blocked = preview(scene_for(installed_site, listed))
    assert isinstance(blocked, RentResult)
    assert (blocked.status, "vast:9" in blocked.detail) == (Status.BLOCKED, True)
    destroyed(installed_site.bound, live(record), 40)
    assert isinstance(preview(scene_for(installed_site, showing())), Preview)


def test_unlabelled_neighbours_of_a_release_are_shown_and_do_not_block(
    installed_site: Site,
) -> None:
    release(installed_site)
    found = preview(scene_for(installed_site, showing(("5", None), ("6", "x"))))
    assert isinstance(found, Preview)
    (note,) = found.notes
    assert "vast:5 (no label)" in note
    assert "vast:6 (label x)" in note
    assert "billing for a released rental attempt" in note
    shown = preview_text(found.prepared, found.prior, *found.notes)
    assert note in shown
    assert RESTRICTED_KEY_WARNING not in shown
    assert UNSEEN_INSTANCES_WARNING not in shown
