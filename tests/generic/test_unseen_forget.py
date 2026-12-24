#!/usr/bin/env python3
# Check forgetting an instance the provider never showed, and what it keeps.
"""Real state; only the provider wire and the operator are scripted."""

import io
from typing import TYPE_CHECKING

import pytest
from destroy_answers import EMPTY, LISTING
from destroy_ledger import recorded
from destroy_records import fresh_rental, instance
from destroy_support import site
from fake_terminal import FakeTerminal
from forget_support import agreed, answered, forget
from rental_fixtures import running
from sighting_support import seen_ids, unseen
from state_fixtures import viewed

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.forgetting import ForgetDeclinedError, StillOnAccountError
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

INSTANCE = ResourceKind.INSTANCE
KEPT = (
    "SELECT a.status, a.result_id, a.gone_at, r.volume_cleanup, r.cleanup_policy "
    "FROM attempt a JOIN rental r USING (op_id) WHERE a.kind = 'instance'"
)


def test_advance_consent_is_refused(tmp_path: Path) -> None:
    place = site(tmp_path)
    instance(place, unseen=True)
    with pytest.raises(StateError, match="interactive"):
        forget(place, INSTANCE, 9, EMPTY, confirmation=agreed())
    assert unseen(place.access.root) == ["9"]


def test_a_declined_forget_keeps_it_pending(tmp_path: Path) -> None:
    place = site(tmp_path)
    instance(place, unseen=True)
    no = Confirmation(
        ask=lambda _: "no", output=io.StringIO(), input_stream=FakeTerminal()
    )
    with pytest.raises(ForgetDeclinedError):
        forget(place, INSTANCE, 9, EMPTY, confirmation=no)
    assert unseen(place.access.root) == ["9"]


def test_an_instance_listed_after_the_question_is_kept(tmp_path: Path) -> None:
    place = site(tmp_path)
    instance(place, unseen=True)
    with pytest.raises(StillOnAccountError):
        forget(place, INSTANCE, 9, EMPTY, LISTING, confirmation=answered())
    assert unseen(place.access.root) == ["9"]


def test_a_confirmed_forget_proves_nothing_and_keeps_the_volume(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    fresh_rental(place, unseen=True)
    lines = forget(place, INSTANCE, 9, EMPTY, EMPTY, confirmation=answered())
    assert "destroy-volume vast:11" in lines[-1]
    assert recorded(place) == (("volume", "11"),)
    assert (unseen(place.access.root), seen_ids(place.access.root)) == ([], [])
    with viewed(place.access.root) as db:
        row = db.execute(KEPT).fetchone()
    assert row == ("confirmed", "9", None, "settled", "settled")
    with running(place.bound):
        pass
