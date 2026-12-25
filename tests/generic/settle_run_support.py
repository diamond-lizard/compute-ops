#!/usr/bin/env python3
# Settle one attempt with a scripted lookup over an account which lists nothing.
"""State is real; the lookup and the answer are the caller's."""

from typing import TYPE_CHECKING

from fake_waiting import FakeClock, instant_waiting
from returned_listing_support import Listing

from compute_ops.core.settle_attempt import Request, settle_attempt
from compute_ops.core.settlement_session import Session

if TYPE_CHECKING:
    from compute_ops.core.confirmation import Confirmation
    from compute_ops.core.settlement_lookup import Lookup
    from compute_ops.core.state_access import StateAccess


def run(
    access: StateAccess, lookup: Lookup, attempt_id: str, ask: Confirmation
) -> None:
    """Settle one attempt with this paired session, never really waiting."""
    request = Request(attempt_id, ask, instant_waiting(FakeClock()))
    session = Session(access, lookup, Listing())
    settle_attempt(access.root, lambda _: session, request)
