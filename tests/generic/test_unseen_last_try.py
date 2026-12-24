#!/usr/bin/env python3
# Check that a read which finds the instance on the last try is kept as a sighting.
"""Real state and the real destroy path; only the provider port is scripted."""

from typing import TYPE_CHECKING

import pytest
from destroy_ledger import deletions
from destroy_resume_support import KindPort, resume
from port_script_support import Before
from sighting_support import seen_ids, unseen
from test_unseen_settlement import GOAL, MISSED, SEND, hidden

from compute_ops.core.destroy_resume_results import Status
from compute_ops.core.destroy_run import destroy
from compute_ops.core.destroy_spend import BudgetSpentError
from compute_ops.core.state.deletion_types import Presence

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

SPENT = (("instance", "9", "exhausted"),)


def now_an_ordinary_instance(place: Site) -> None:
    """Expect it seen, so no longer reported as never shown."""
    assert (unseen(place.access.root), seen_ids(place.access.root)) == ([], ["9"])
    assert deletions(place) == SPENT


def test_a_listing_after_a_not_found_reply_is_a_sighting(tmp_path: Path) -> None:
    place, preview = hidden(tmp_path)
    port = KindPort([Presence.ABSENT, Presence.ABSENT, Presence.LIVE], [MISSED])
    with pytest.raises(BudgetSpentError):
        destroy(port, place.access, GOAL, preview, place.plan(1, 5))
    assert port.sends == [SEND]
    now_an_ordinary_instance(place)


def test_a_look_after_an_interrupted_try_is_a_sighting(tmp_path: Path) -> None:
    place, preview = hidden(tmp_path)
    crash = KindPort([Presence.ABSENT], [Before(RuntimeError("killed"))])
    with pytest.raises(RuntimeError, match="killed"):
        destroy(crash, place.access, GOAL, preview, place.plan(1, 5))
    port = KindPort([Presence.LIVE])
    (done,) = resume(place, port)
    assert (done.status, port.sends) == (Status.EXHAUSTED, [])
    now_an_ordinary_instance(place)
