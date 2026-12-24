#!/usr/bin/env python3
# Check keeping cancels an unfinished deletion of the volume it keeps.
"""Real state; the later rent's recheck fails the test on any delete request."""

from typing import TYPE_CHECKING

import pytest
from adoption_fixtures import Operator
from adoption_recovery_support import facts
from create_attempt_support import Lookup
from destroy_support import site
from rental_later_recovery_support import recover
from returned_adoption_checks import keep, rows
from returned_keeping_support import (
    ask_volume_delete,
    owed_confirmed,
    released_with_volume,
    send_volume_delete,
)
from state_fixtures import viewed

from compute_ops.core.adoption_types import AdoptionDeclinedError
from compute_ops.core.state.outstanding import Obligation, outstanding
from compute_ops.core.state.resumable_deletes import resumable_ids
from compute_ops.providers.base import provider_observation as obs
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from destroy_support import Site

type Make = Callable[[Site], str]
type Ask = Callable[[Site], None]

MAKES = [owed_confirmed, released_with_volume]
ASKS = [(ask_volume_delete, False), (send_volume_delete, True)]
VOLUME = (ResourceId("vast", "11"), ResourceKind.VOLUME)
_DELETION = "SELECT outcome, retired_at IS NULL, resolved_at IS NULL FROM deletion"
_TRIES = "SELECT outcome FROM delete_try"


@pytest.mark.parametrize("make", MAKES)
@pytest.mark.parametrize(("ask", "sent"), ASKS)
def test_keeping_cancels_the_deletion_and_no_rental_sends_it(
    tmp_path: Path, make: Make, ask: Ask, *, sent: bool
) -> None:
    place, operator = site(tmp_path), Operator()
    label = make(place)
    ask(place)
    tries = rows(place, _TRIES)
    keep(place, label, operator)
    text = operator.shown.getvalue()
    assert "An unfinished deletion of volume vast:11 is cancelled" in text
    assert ("may still take effect" in text) is sent
    assert rows(place, _DELETION) == [("pending", 0, int(sent))]
    assert rows(place, _TRIES) == tries
    with viewed(place.bound.root) as db:
        assert resumable_ids(db) == ()
        assert outstanding(db) == ({VOLUME: Obligation.DISCLOSE} if sent else {})
    found, port = recover(place.bound, Lookup([obs.CompleteNegative()]))
    assert (found.handled, port.looked) == ((), [])


@pytest.mark.parametrize("make", MAKES)
def test_declining_leaves_the_deletion_pending(tmp_path: Path, make: Make) -> None:
    place = site(tmp_path)
    label = make(place)
    ask_volume_delete(place)
    before = (facts(place), rows(place, _DELETION))
    with pytest.raises(AdoptionDeclinedError):
        keep(place, label, Operator("no"))
    assert (facts(place), rows(place, _DELETION)) == before
    assert before[1] == [("pending", 1, 1)]
