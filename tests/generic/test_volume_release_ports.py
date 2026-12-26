#!/usr/bin/env python3
# Check which session ports a volume release reads, with make pytest.
"""Neither the label lookup nor the instance listing is read for a volume."""

from typing import TYPE_CHECKING

from fake_waiting import FakeClock, instant_waiting
from listed_wire_support import answered
from returned_listing_support import FAILED, Listing, Volumes
from settle_attempt_support import FakeLookup, Operator, access_to, pending, status

from compute_ops.core.settle_attempt import Request, settle_attempt
from compute_ops.core.settlement_session import Session
from compute_ops.core.state.attempts import AttemptStatus

if TYPE_CHECKING:
    from pathlib import Path


def test_a_volume_release_lists_no_instance(tmp_path: Path) -> None:
    bound, attempt = pending(tmp_path, volume=True)
    access, _ = access_to(bound)
    lookup, listing, volumes = FakeLookup([]), Listing([FAILED]), Volumes()
    session = Session(access, lookup, listing, volumes)
    ask, _ = answered(Operator())
    request = Request(attempt.attempt_id, ask, instant_waiting(FakeClock()))
    settle_attempt(access.root, lambda _: session, request)
    assert (listing.reads, lookup.calls, volumes.reads) == (0, [], 2)
    assert status(bound.root, attempt.attempt_id) is AttemptStatus.RELEASED
