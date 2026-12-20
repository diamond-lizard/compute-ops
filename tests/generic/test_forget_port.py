#!/usr/bin/env python3
# Check forgetting through a scripted neutral observer, then Vast's own limits.
"""Exact kind and qualified ID, complete absence twice, and unknown refuses."""

from typing import TYPE_CHECKING

import pytest
from destroy_answers import UNLISTED
from destroy_ledger import recorded
from fake_transport import ok
from forget_support import agreed, forget
from port_support import Port
from resource_fixtures import adopted

from compute_ops.core.deletion_port import PresenceUnknownError, Target
from compute_ops.core.forget_run import forget as forget_target
from compute_ops.core.forgetting import StillOnAccountError
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceId, ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

INSTANCE, VOLUME = ResourceKind.INSTANCE, ResourceKind.VOLUME
OPAQUE = "pod_east:12"


def forgotten(place: Site, seen: Port, provider: str = "vast") -> None:
    goal = Target(ResourceId(provider, OPAQUE), INSTANCE)
    forget_target(seen, place.access, goal, agreed())


def test_an_opaque_id_forgets_only_its_kind_after_two_complete_absences(
    installed_site: Site,
) -> None:
    place = installed_site
    adopted(place.bound, OPAQUE, INSTANCE)
    adopted(place.bound, OPAQUE, VOLUME)
    seen = Port([Presence.ABSENT])
    forgotten(place, seen)
    assert recorded(place) == (("volume", OPAQUE),)
    assert seen.looked == [(OPAQUE, True)] * 2


def test_unknown_or_live_evidence_forgets_nothing(installed_site: Site) -> None:
    place = installed_site
    adopted(place.bound, OPAQUE, INSTANCE)
    for script, error in (
        ([Presence.UNKNOWN], PresenceUnknownError),
        ([Presence.ABSENT, Presence.UNKNOWN], PresenceUnknownError),
        ([Presence.ABSENT, Presence.LIVE], StillOnAccountError),
    ):
        with pytest.raises(error, match=f"instance vast:{OPAQUE}"):
            forgotten(place, Port(script))
    assert recorded(place) == (("instance", OPAQUE),)


def test_a_target_of_another_provider_is_refused(installed_site: Site) -> None:
    place = installed_site
    adopted(place.bound, OPAQUE, INSTANCE)
    seen = Port([Presence.ABSENT])
    with pytest.raises(StateError, match="different provider"):
        forgotten(place, seen, provider="another")
    assert (seen.looked, recorded(place)) == ([], (("instance", OPAQUE),))


def test_vast_cannot_prove_a_volume_or_an_uncounted_listing_absent(
    installed_site: Site,
) -> None:
    place = installed_site
    adopted(place.bound, "7", VOLUME)
    adopted(place.bound, "9", INSTANCE)
    with pytest.raises(PresenceUnknownError, match="volume vast:7"):
        forget(place, VOLUME, 7, UNLISTED)
    uncounted = ok('{"instances": [], "next_token": null}')
    with pytest.raises(PresenceUnknownError, match="instance vast:9"):
        forget(place, INSTANCE, 9, uncounted)
    assert recorded(place) == (("instance", "9"), ("volume", "7"))
