#!/usr/bin/env python3
# Stop rents on a late settlement or a refusal without losing what was already done.
"""Providers and people are scripted; the writer, locks, stamps and state are real."""

from typing import TYPE_CHECKING

import pytest
from create_attempt_support import LOST
from creation_support import status_of
from destroy_resume_support import KindPort, strand
from port_support import at
from rent_lifecycle_support import Voices, rent_at
from rent_preview_support import Scene, preview
from returned_listing_support import Listing, Volumes
from settle_attempt_support import FakeLookup
from test_rent_retry_lifecycle import lost_instance_site, sessions

from compute_ops.core.rent_types import RentResult, Status
from compute_ops.core.rental_selection_types import Refusal, SelectionError
from compute_ops.core.retry_quit_choice import Disposition
from compute_ops.core.settlement_session import Session
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.deletion_types import Presence
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_observation import ExactMatch, Inconclusive

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

FOUND = ExactMatch(ResourceId("vast", "42"))


@pytest.mark.parametrize("why", [*Inconclusive, FOUND])
def test_a_late_or_unproved_settlement_leaves_the_attempt_unresolved(
    tmp_path: Path, why: Inconclusive | ExactMatch[ResourceId]
) -> None:
    site = lost_instance_site(tmp_path)
    pair = Session(site.access, FakeLookup([why]), Listing(), Volumes())
    voices = Voices(site.bound.root, {"retry": "retry"})
    result = rent_at(site, voices, sessions=lambda _: pair)
    assert result.outcome is not None
    assert result.outcome.disposition is Disposition.UNRESOLVED
    assert (result.status, result.earlier) == (Status.FOLLOW_UP, ())
    assert result.delivery is not None
    said = "vast:42 was returned" if why is FOUND else "Cannot rule out"
    assert said in result.detail
    (first,) = site.instance_orders
    assert status_of(site.bound, first.attempt.attempt_id) is AttemptStatus.UNCLEAR
    assert len(site.volume_orders) == 1


def test_a_refusal_in_a_fresh_retry_keeps_the_earlier_round(tmp_path: Path) -> None:
    site = lost_instance_site(tmp_path)

    def revoke() -> ResourceId:
        site.market.registered = ()
        raise LOST

    site.instances[0] = revoke
    voices = Voices(site.bound.root, {"retry": "retry"})
    result = rent_at(site, voices, sessions=sessions(site))
    (earlier,) = result.earlier
    assert earlier.outcome is not None
    assert earlier.outcome.disposition is Disposition.RETRY
    assert result.status is Status.FOLLOW_UP
    assert result.delivery is earlier.delivery
    assert "key" in result.detail.lower()
    (first,) = site.instance_orders
    assert status_of(site.bound, first.attempt.attempt_id) is AttemptStatus.RELEASED
    assert len(site.volume_orders) == 1


def test_a_refusal_after_earlier_work_is_blocked_with_that_work(
    installed_site: Site,
) -> None:
    strand(installed_site, at())
    port = KindPort([Presence.ABSENT])
    scene = Scene(installed_site.access, installed_site.bound.account, port=port)
    scene.market.registered = ()
    found = preview(scene)
    assert isinstance(found, RentResult)
    assert found.status is Status.BLOCKED
    assert "Earlier deletion" in found.detail
    assert "key not registered" in found.detail


def test_a_refusal_with_no_earlier_work_keeps_its_type(installed_site: Site) -> None:
    scene = Scene(installed_site.access, installed_site.bound.account)
    scene.market.registered = ()
    with pytest.raises(SelectionError) as caught:
        preview(scene)
    assert caught.value.reason is Refusal.KEY_MISSING
