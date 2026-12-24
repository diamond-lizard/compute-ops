#!/usr/bin/env python3
# Check which ways out a stopping instance is offered, and that they work.
"""Real state, writes and writer; only the listing is scripted."""

from typing import TYPE_CHECKING

from rent_preview_support import preview
from resource_fixtures import destroyed
from returned_adoption_checks import keep
from returned_adoption_support import manual_record, release
from returned_listing_support import showing
from returned_scene_support import scene_for
from unrecorded_support import STRAY, blocked

from compute_ops.core.rent_preview import Preview
from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.providers.base.identity import ResourceId, ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site


def test_adopting_ends_the_stop(installed_site: Site) -> None:
    assert "vast:9" in blocked(installed_site, ("9", STRAY))
    keep(installed_site, STRAY)
    found = preview(scene_for(installed_site, showing(("9", STRAY))))
    assert isinstance(found, Preview)


def test_destroying_ends_the_stop_once_the_instance_is_gone(
    installed_site: Site,
) -> None:
    assert "vast:88" in blocked(installed_site, ("88", STRAY))
    identity = ResourceId("vast", "88")
    target = TargetCheck(identity, ResourceKind.INSTANCE, Presence.LIVE)
    destroyed(installed_site.bound, target)
    assert isinstance(preview(scene_for(installed_site, showing())), Preview)


def test_a_second_bearer_of_a_recorded_label_can_only_be_destroyed(
    installed_site: Site,
) -> None:
    label = manual_record(installed_site).target.label
    text = blocked(installed_site, ("9", label), ("55", label))
    assert "'compute-ops destroy-instance vast:55'" in text
    assert "cannot be kept with 'compute-ops adopt --instance vast:55'" in text
    assert "listed instance vast:9 carries the same label" in text
    assert "keep it with" not in text
    assert "vast:9 (label" not in text


def test_two_returns_sharing_a_label_are_not_offered_adoption(
    installed_site: Site,
) -> None:
    label = release(installed_site)
    text = blocked(installed_site, ("88", label), ("89", label))
    assert "listed instance vast:89 carries the same label" in text
    assert "listed instance vast:88 carries the same label" in text
    assert "keep it with" not in text


def test_a_released_instance_is_named_once(installed_site: Site) -> None:
    label = release(installed_site)
    text = blocked(installed_site, ("88", label))
    assert text.count("Instance vast:88") == 1
    assert "no current record" not in text
    assert "released the rental attempt" in text
