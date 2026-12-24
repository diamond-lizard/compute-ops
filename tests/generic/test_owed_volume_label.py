#!/usr/bin/env python3
# Check a volume held for an instance found only by its label is just disclosed.
"""Real state and rent preparation; the provider port and listing are scripted."""

from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH
from destroy_ledger import recorded
from rent_preview_support import REQUEST
from rental_charge_support import assessed, resolving
from returned_listing_support import showing
from returned_scene_support import scene_for
from returned_volume_support import (
    Surveyed,
    gone_rental,
    recovering,
    released_rental,
)
from state_fixtures import decided

from compute_ops.core.rent_preview import Preview, prepare
from compute_ops.core.state.delete_evidence import DeleteReport, Reply
from compute_ops.core.state.delete_intent import Consent
from compute_ops.core.state.deletion_types import DeleteBudget, Presence, TargetCheck
from compute_ops.core.state.deletions import Deletion
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_effects import Receipt
from compute_ops.core.state.operation_handoff import debit, settle
from compute_ops.core.state.operations import begin
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceId, ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

LATE = TargetCheck(ResourceId("vast", "88"), ResourceKind.INSTANCE, Presence.LIVE)
VOLUME = ResourceId("vast", "11"), ResourceKind.VOLUME


def acknowledged_late(place: Site) -> None:
    """Destroy the unrecorded instance 88, acknowledged and not confirmed."""
    account = place.bound.account
    consent = Consent(LATE, DeleteBudget(1, 30), confirmed=True)
    with writer(place.bound.root) as owner:
        intent = begin(owner, decided(owner, account, 40), consent)
        assert isinstance(intent, Deletion)
        spent = debit(owner, decided(owner, account, 41), intent, LATE)
        reply = Receipt(spent, DeleteReport(Reply.DELETED))
        settle(owner, decided(owner, account, 42), reply)


@pytest.mark.parametrize("released", [True, False], ids=["released", "gone"])
def test_the_volume_is_disclosed_and_never_deleted_while_listed(
    installed_site: Site, *, released: bool
) -> None:
    if released:
        label = released_rental(installed_site, FRESH, "11")
    else:
        label = gone_rental(installed_site, FRESH, "11", "9")
    acknowledged_late(installed_site)
    listed = {"": [Presence.LIVE], "9": [Presence.LIVE]}
    port = Surveyed([Presence.LIVE], shows=listed)
    scene = scene_for(installed_site, showing(("88", label)))
    scene.port = port
    with writer(scene.access.root) as owner:
        found = prepare(owner, scene.access, REQUEST, recovering(scene, port))
    assert isinstance(found, Preview)
    assert VOLUME in [item.fact.key for item in found.assessment.items]
    assert port.sends == []
    assert ("volume", "11") in recorded(installed_site)


def test_without_the_label_listed_the_volume_is_still_owed(
    installed_site: Site,
) -> None:
    released_rental(installed_site, FRESH, "11")
    acknowledged_late(installed_site)
    port = Surveyed([Presence.LIVE])
    with pytest.raises(StateError, match="run the rental again"):
        assessed(installed_site, resolving(installed_site, port))
    assert port.sends == []
