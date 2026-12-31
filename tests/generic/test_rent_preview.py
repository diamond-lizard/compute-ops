#!/usr/bin/env python3
# Check a rent's writer-held preparation against real state and scripted providers.
"""Preparation asks nobody, reaches no mutation and keeps the final local stamp."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from create_attempt_support import exact
from rent_preview_support import REQUEST, Scene, preview, reopened, survivor
from rental_later_recovery_support import interrupted
from rental_selection_market_support import NEW
from rental_selection_terms_support import FakeVolumes

from compute_ops.core.rent_preview import Preview
from compute_ops.core.rent_types import RentResult, Status
from compute_ops.core.rental_selection_summary import describe
from compute_ops.core.rental_selection_types import Refusal, SelectionError
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.providers.base import provider_observation as obs

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site


def prepared(scene: Scene) -> Preview:
    found = preview(scene)
    assert isinstance(found, Preview)
    return found


def test_quiet_state_keeps_exact_terms_and_the_final_stamp(
    installed_site: Site,
) -> None:
    scene = Scene(installed_site.access, installed_site.bound.account)
    found = prepared(scene)
    stamp = local_evidence(scene.access.root).observed
    assert found.prepared.observed == found.assessment.scope.observed == stamp
    assert (found.assessment.items, found.first) == ((), found.prepared.terms)
    assert scene.market.calls == ["access", "access", "keys", "quote 77"]


def test_a_fresh_volume_is_the_first_quote(installed_site: Site) -> None:
    scene = Scene(installed_site.access, installed_site.bound.account)
    scene.volumes = FakeVolumes()
    found = preview(scene, replace(REQUEST, selection=NEW))
    assert isinstance(found, Preview)
    choice = found.prepared.volume
    assert choice is not None
    assert found.first == found.assessment.scope.quote == choice.terms
    assert found.first != found.prepared.terms
    sold = "New volume from offer vast:333: allocation 128 GiB"
    assert sold in describe(found.prepared)


def test_a_survivor_is_acknowledgeable_and_a_vanished_one_settles(
    installed_site: Site,
) -> None:
    scene = survivor(installed_site)
    (item,) = prepared(scene).assessment.items
    assert item.presence is Presence.LIVE
    scene.port.seen[:] = [Presence.ABSENT]
    before = local_evidence(scene.access.root).observed
    found = prepared(scene)
    after = local_evidence(scene.access.root).observed
    assert found.assessment.items == ()
    assert found.prepared.observed == found.assessment.scope.observed == after
    assert after != before


@pytest.mark.parametrize(
    ("stage", "answer", "word"),
    [
        ("sent", exact("77"), "found and recorded"),
        ("instance", obs.Inconclusive.LABELS_UNAVAILABLE, "unresolved"),
    ],
)
def test_earlier_creations_stop_the_invocation_before_any_quote(
    tmp_path: Path, stage: str, answer: object, word: str
) -> None:
    scene = reopened(interrupted(tmp_path, stage), answer)
    found = preview(scene)
    assert isinstance(found, RentResult)
    assert (found.status, word in found.detail) == (Status.BLOCKED, True)
    assert scene.market.calls == ["access"]


def test_an_unbound_account_pauses_before_any_recovery(tmp_path: Path) -> None:
    scene = reopened(interrupted(tmp_path, "sent"), exact("77"))
    scene.market.account = replace(scene.account, account_id="0002:other")
    with pytest.raises(SelectionError) as caught:
        preview(scene)
    assert (caught.value.reason, scene.lookup.calls) == (Refusal.ACCOUNT, [])
