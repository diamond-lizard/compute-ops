#!/usr/bin/env python3
# Arrange one failed rental beside an unclear one with the candidate 77.
"""The older rental's cleanup stopped on an unreadable read, so its charges show."""

from dataclasses import replace
from typing import TYPE_CHECKING

from attempt_support import INSTANCE, POLICY, prepared
from create_attempt_support import Lookup
from creation_support import started
from destroy_resume_support import KindPort
from operation_support import decision, update
from rental_charge_support import assessed, resolving
from state_support import ACCOUNT

from compute_ops.core.destroy_resume_results import Resolved
from compute_ops.core.rental_cleanup import cleanup_rental
from compute_ops.core.state.attempts import Attempt, mark_unclear
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.exposure import ExposureReview
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operations import RentalStart, begin
from compute_ops.providers.base.provider_observation import CompleteNegative

if TYPE_CHECKING:
    from destroy_support import Site


def failed_elsewhere(place: Site, native: str) -> None:
    """Fail a rental holding this seen instance, leaving its delete to do."""
    port = KindPort([Presence.UNKNOWN])
    resolved = Resolved(port, place.bound.account)
    with started(place.bound) as run:
        run.confirm(native, looked_up=True)
        cleanup_rental(run, Lookup([CompleteNegative()]), resolved, lambda _: None)


def unclear_77(place: Site) -> str:
    """Leave an unclear rental with candidate 77, ordered before any other.

    Outstanding charges, if any, are acknowledged as the admission requires.
    """
    found = assessed(place, resolving(place, KindPort([Presence.UNKNOWN])))
    review = ExposureReview(found.scope, found.scope, found.others)
    request = replace(prepared(INSTANCE), exposure=review)
    with writer(place.bound.root) as owner:
        start = RentalStart(POLICY, request)
        attempt = begin(owner, decision(owner, 0), start)
        assert isinstance(attempt, Attempt)
        with update(owner) as db:
            mark_unclear(db, ACCOUNT, attempt.attempt_id, 3, "77")
    return attempt.attempt_id
