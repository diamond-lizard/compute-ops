#!/usr/bin/env python3
# Check a real Vast-shaped adoption: exact instance, later-page label, real consent.
"""Only reads reach the provider; the local record is the one manual adoption."""

from typing import TYPE_CHECKING

from adoption_fixtures import Operator
from adoption_support import LABEL
from host_key_fakes import FREE, OWNED
from state_fixtures import viewed
from vast_adoption_support import adopt_it, later_page, scene, volumes

from compute_ops.core.recovery_permissions import recovery_pending
from compute_ops.core.state.adoption_lookup import Disposition
from compute_ops.core.state.resources import Provenance, Target, recorded
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

INSTANCE, VOLUME = ResourceKind.INSTANCE, ResourceKind.VOLUME


def test_an_instance_with_its_label_on_a_later_page_is_adopted_after_consent(
    tmp_path: Path,
) -> None:
    this, operator = scene(tmp_path, later_page() * 2), Operator()
    done = adopt_it(this, INSTANCE, "9", operator)
    target = Target(ResourceId("vast", "9"), INSTANCE, LABEL)
    assert (done.disposition, done.resource.target) == (Disposition.MANUAL, target)
    saved = done.resource
    assert (saved.provenance, saved.attempt_id) == (Provenance.MANUAL, None)
    assert operator.asked == 1
    requests = this.transport.requests
    assert len(requests) == 6
    assert {request.method for request in requests} == {"GET"}
    assert "after_token=t" in requests[2].url
    assert this.transport.probes == [FREE] * 3 + [OWNED] * 3
    with viewed(this.place.bound.root) as db:
        assert recorded(db, target.identity, INSTANCE) == saved
        assert db.execute("SELECT count(*) FROM attempt").fetchone() == (0,)
    assert not recovery_pending(this.place.bound.root)


def test_a_uniquely_named_volume_is_adopted_after_consent(tmp_path: Path) -> None:
    disk = {"id": 11, "name": LABEL, "status": "active"}
    this, operator = scene(tmp_path, [volumes([disk])] * 4), Operator()
    done = adopt_it(this, VOLUME, "11", operator)
    target = Target(ResourceId("vast", "11"), VOLUME, LABEL)
    assert (done.disposition, done.resource.target) == (Disposition.MANUAL, target)
    assert operator.asked == 1
    assert [request.method for request in this.transport.requests] == ["GET"] * 4
    with viewed(this.place.bound.root) as db:
        assert recorded(db, target.identity, VOLUME) == done.resource


def test_the_preview_shows_unknown_charges_and_no_accepted_terms(
    tmp_path: Path,
) -> None:
    this, operator = scene(tmp_path, later_page() * 2), Operator()
    adopt_it(this, INSTANCE, "9", operator)
    text = operator.shown.getvalue()
    assert f"instance vast:9 (label {LABEL})" in text
    assert "Charges: unknown; the provider showed no rate" in text
    assert "Accepted terms: none; a manual adoption has no accepted terms" in text
