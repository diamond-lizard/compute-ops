#!/usr/bin/env python3
# Imported by forced forget CLI tests which need rentals in a particular state.
"""Real state transitions; no rows are written by hand here."""

from dataclasses import replace
from typing import TYPE_CHECKING

from attempt_support import INSTANCE, POLICY
from destroy_support import site
from rental_fixtures import Execution, offer, running
from state_fixtures import decided

from compute_ops.core.state.attempts import Attempt
from compute_ops.core.state.cleanup import recover_rental
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.exposure import Exposure, ExposureReview, ExposureScope
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operations import RentalStart, begin
from compute_ops.core.state.sightings import record_sighting
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site


def _seen(run: Execution, native: str, *, failed: bool) -> None:
    """Confirm the running rental's instance, seen, and failed if asked."""
    target = run.confirm(native).target
    with run.step() as db:
        record_sighting(db, target.identity, target.kind, run.now)
        if failed:
            recover_rental(db, run.bound.account, run.attempt.op_id, run.now)


def failed_rental(folder: Path) -> tuple[Site, str]:
    """Record a failed rental whose instance 9 still has to be cleaned up."""
    place = site(folder / "s")
    with running(place.bound) as run:
        _seen(run, "9", failed=True)
        return place, run.attempt.op_id


def two_rentals(folder: Path) -> Site:
    """Record a failed rental of 9 and, its charges acknowledged, one of 12."""
    place, _ = failed_rental(folder)
    bound = place.bound
    nine = ResourceId(bound.account.provider, "9")
    left = Exposure(nine, ResourceKind.INSTANCE, Presence.UNKNOWN, None)
    with writer(bound.root) as held:
        choice = decided(held, bound.account, 20)
        account = bound.account.account_id
        scope = ExposureScope(
            choice.expected,
            nine.provider,
            account,
            POLICY,
            INSTANCE,
            frozenset({left}),
        )
        review = ExposureReview(scope, scope)
        ask = replace(offer(bound.root, INSTANCE), exposure=review)
        started = begin(held, choice, RentalStart(POLICY, ask))
        assert isinstance(started, Attempt)
        _seen(Execution(held, bound, started, 20), "12", failed=False)
    return place
