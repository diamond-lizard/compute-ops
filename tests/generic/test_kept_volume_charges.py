#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_kept_volume_charges.py
"""A volume kept for good is charged before each rental while it exists."""

from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH
from installation_support import restore_copy
from rental_fixtures import running
from resource_fixtures import absent, destroyed
from returned_volume_support import released_rental
from shared_volume_support import port_listing, rented
from state_fixtures import viewed

from compute_ops.core.rent_preview import Preview
from compute_ops.core.rental_charge_choice import (
    UnacknowledgedError,
    confirm,
    describe,
)
from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.core.state.volume_kept import keep_volume, volumes_kept_for_good
from compute_ops.providers.base.identity import ResourceId, ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site
    from shared_volume_support import Using
    from state_fixtures import Bound

VOLUME = ResourceId("vast", "11")
LISTED = TargetCheck(VOLUME, ResourceKind.VOLUME, Presence.LIVE)
_RENTAL = "SELECT cleanup_policy, volume_cleanup FROM rental"


def _keeping(place: Site) -> Using:
    released_rental(place, FRESH, "11")
    port = port_listing("88", "89")
    rented(place, port)
    port.listed = []
    return port


def _charged(place: Site, port: Using) -> list[ResourceId]:
    found = rented(place, port)
    assert isinstance(found, Preview)
    return [item.fact.identity for item in found.assessment.items]


def test_a_kept_volume_is_charged_before_every_later_rental(
    installed_site: Site,
) -> None:
    port = _keeping(installed_site)
    assert _charged(installed_site, port) == [VOLUME]
    found = rented(installed_site, port)
    assert isinstance(found, Preview)
    shown = found.assessment
    assert "destroy-volume vast:11" in describe(shown, "compute-ops")
    with pytest.raises(UnacknowledgedError):
        confirm(shown, shown.scope, None)
    assert port.sends == []


@pytest.mark.parametrize("forgotten", [False, True], ids=["destroyed", "forgotten"])
def test_a_destroyed_or_forgotten_volume_is_charged_no_more(
    installed_site: Site, *, forgotten: bool
) -> None:
    port = _keeping(installed_site)
    if forgotten:
        absent(installed_site.bound, LISTED, 100, forget=True)
    else:
        destroyed(installed_site.bound, LISTED, 100)
    assert _charged(installed_site, port) == []


def test_a_restore_keeps_telling_a_kept_volume_apart(
    installed_bound: Bound,
) -> None:
    with running(installed_bound, FRESH) as run:
        run.confirm("11")
        run.dispatch_instance()
        run.unclear()
        with run.step() as db:
            keep_volume(db, run.attempt.op_id, run.now)
    root = installed_bound.root
    restore_copy(root, local_evidence(root).observed, installed_bound.account)
    with viewed(root) as db:
        assert volumes_kept_for_good(db) == (VOLUME,)
        assert db.execute(_RENTAL).fetchall() == [("retired", "settled")]
