#!/usr/bin/env python3
# Settle one attempt with a scripted lookup over an account which lists nothing.
"""State is real; the lookup and the answer are the caller's."""

from typing import TYPE_CHECKING

from fake_waiting import FakeClock, instant_waiting
from returned_listing_support import Listing, Volumes

from compute_ops.core.settle_attempt import Request, settle_attempt
from compute_ops.core.settlement_session import Session

if TYPE_CHECKING:
    from compute_ops.core.confirmation import Confirmation
    from compute_ops.core.settlement_lookup import Lookup
    from compute_ops.core.state_access import StateAccess


def run(access: StateAccess, lookup: Lookup, attempt_id: str, ask: Confirmation) -> int:
    """Settle one attempt without really waiting; count its volume listing reads."""
    request = Request(attempt_id, ask, instant_waiting(FakeClock()))
    volumes = Volumes()
    session = Session(access, lookup, Listing(), volumes)
    settle_attempt(access.root, lambda _: session, request)
    return volumes.reads
