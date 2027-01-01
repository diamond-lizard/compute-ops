#!/usr/bin/env python3
# Check consent is bound to the installation and facts the operator was shown.
"""Another installation voids an answer; a new revision is compared afresh."""

from dataclasses import replace
from decimal import Decimal
from functools import partial
from typing import TYPE_CHECKING

from destroy_answers import DELETED, EMPTY, LIVE, deletes
from destroy_binding_support import other_volume, refused, replaced
from destroy_ledger import deletions, recorded
from destroy_records import fresh_rental, instance
from destroy_recovery_support import asked
from destroy_support import destroy_instance, site
from fake_transport import ScriptedTransport
from resource_fixtures import absent, adopted, live
from shown_support import shown

from compute_ops.core.destroy_preview import UNCLAIMED, DestructionPreview
from compute_ops.core.state.terms import InstanceTerms, Quote
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path


def test_an_installation_replaced_at_the_prompt_voids_the_answer(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    adopted(place.bound, "11", ResourceKind.VOLUME)
    preview = shown(place, ResourceKind.VOLUME, 11)
    during = partial(replaced, place)
    refused(place, preview, "Local state changed", during, ResourceKind.VOLUME)


def test_a_new_revision_with_the_same_facts_still_proceeds(tmp_path: Path) -> None:
    place = site(tmp_path)
    instance(place)
    plan = asked(place, during=lambda: other_volume(place))
    transport = ScriptedTransport([LIVE, DELETED, EMPTY])
    destroy_instance(place, transport, plan, preview=shown(place))
    assert deletes(transport.requests) == ["/api/v0/instances/9/"]
    assert deletions(place) == (("instance", "9", "deleted"),)


def test_a_new_revision_with_a_different_label_is_refused(tmp_path: Path) -> None:
    place = site(tmp_path)
    disk, _ = fresh_rental(place)
    preview = shown(place, ResourceKind.VOLUME, 11)

    def relabelled() -> None:
        absent(place.bound, live(disk), forget=True)
        adopted(place.bound, "11", ResourceKind.VOLUME)

    refused(place, preview, "Local state changed", relabelled, ResourceKind.VOLUME)
    assert ("volume", "11") in recorded(place)


def test_a_new_revision_with_a_different_accepted_rate_is_refused(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    instance(place)
    preview = shown(place)
    assert preview.read is not None
    assert preview.read.quote is not None
    terms = preview.read.quote.terms
    assert isinstance(terms, InstanceTerms)
    assert terms.hourly_rate is not None
    dearer = replace(terms, hourly_rate=terms.hourly_rate + Decimal(1))
    other = Quote("offer:001", "USD", dearer)
    stale = replace(preview, read=replace(preview.read, quote=other))
    other_volume(place)
    refused(place, stale, "Local state changed")


def test_a_preview_not_read_from_local_state_cannot_authorise_a_destroy(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    instance(place)
    pure = DestructionPreview(what="instance 9", label=UNCLAIMED, detail="it exists")
    refused(place, pure, "not read from local state")
    assert recorded(place) == (("instance", "9"),)
