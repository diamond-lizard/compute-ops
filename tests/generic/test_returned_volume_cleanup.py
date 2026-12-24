#!/usr/bin/env python3
# Check that automatic cleanup keeps a fresh volume while its instance may exist.
"""The later rent's own preparation cleans up, over real state."""

from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH
from destroy_ledger import deletions, recorded
from rent_preview_support import REQUEST
from returned_listing_support import showing
from returned_scene_support import scene_for
from returned_volume_support import (
    Surveyed,
    gone_rental,
    recovering,
    released_rental,
)

from compute_ops.core.deletion_port import Sent
from compute_ops.core.rent_preview import prepare
from compute_ops.core.rent_types import RentResult, Status
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.locks import writer

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site
    from rent_preview_support import Scene

    from compute_ops.core.rent_preview import Preview


def rented(scene: Scene, port: Surveyed) -> Preview | RentResult:
    ports = recovering(scene, port)
    with writer(scene.access.root) as owner:
        return prepare(owner, scene.access, REQUEST, ports)


@pytest.mark.parametrize("seen", [Presence.LIVE, Presence.UNKNOWN])
def test_a_listed_or_unreadable_instance_keeps_its_volume_and_is_named(
    installed_site: Site, seen: Presence
) -> None:
    label = gone_rental(installed_site, FRESH, "11", "9")
    port = Surveyed([Presence.LIVE], shows={"9": [seen]})
    scene = scene_for(installed_site, showing(("9", label)))
    found = rented(scene, port)
    assert isinstance(found, RentResult)
    assert found.status is Status.BLOCKED
    assert "volume vast:11 was kept" in found.detail
    assert "destroy-instance vast:9" in found.detail
    assert port.surveys == [("9", label)]
    assert port.sends == []
    assert deletions(installed_site) == ()
    assert ("volume", "11") in recorded(installed_site)


def test_an_absent_instance_lets_its_volume_be_deleted(installed_site: Site) -> None:
    label = gone_rental(installed_site, FRESH, "11", "9")
    port = Surveyed([Presence.LIVE], [Sent(Reply.DELETED)])
    rented(scene_for(installed_site, showing()), port)
    # Before the delete is recorded, and again before it is sent.
    assert port.surveys == [("9", label)] * 2
    assert port.sends == [("volume", "11")]
    assert ("volume", "11") not in recorded(installed_site)


def test_a_listed_released_instance_keeps_its_volume(installed_site: Site) -> None:
    label = released_rental(installed_site, FRESH, "11")
    port = Surveyed([Presence.LIVE], shows={"": [Presence.LIVE]})
    found = rented(scene_for(installed_site, showing(("88", label))), port)
    assert isinstance(found, RentResult)
    assert "volume vast:11 was kept" in found.detail
    assert port.surveys == [("", label)]
    assert port.sends == []
    assert deletions(installed_site) == ()
