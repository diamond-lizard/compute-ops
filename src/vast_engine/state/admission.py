#!/usr/bin/env python3
# Validate one rental admission after recovery and before creating an operation.
"""Keep live workloads, uncertain creates and outstanding charges distinct."""

from typing import TYPE_CHECKING

from vast_engine.state.bindings import verify_account
from vast_engine.state.deletion_types import Presence
from vast_engine.state.outstanding import Obligation, Target, outstanding
from vast_engine.state.schema import StateError
from vast_engine.state.transactions import stamp
from vast_engine.state.unresolved_attempts import unresolved

if TYPE_CHECKING:
    import sqlite3

    from vast_engine.state.bindings import VerifiedAccount
    from vast_engine.state.creation_request import CreateRequest
    from vast_engine.state.exposure import ExposureReview
    from vast_engine.state.rental import Rental


def _check_targets(
    db: sqlite3.Connection,
    targets: dict[Target, Obligation],
    review: ExposureReview,
    proof: VerifiedAccount,
) -> None:
    supplied = review.current.targets
    actual = {(item.identity, item.kind) for item in supplied}
    if len(actual) != len(supplied) or actual != targets.keys():
        message = "Outstanding exposure targets changed; reassess before spending"
        raise StateError(message)
    verified = {proof.provider}
    for account in review.other_accounts:
        verify_account(db, account)
        verified.add(account.provider)
    for item in supplied:
        if item.identity.provider not in verified:
            message = "Missing verified account for outstanding charges"
            raise StateError(message)
        if (
            item.presence is Presence.LIVE
            and targets[item.identity, item.kind] is Obligation.RESUME
        ):
            message = "Resume the live deletion target before spending again"
            raise StateError(message)


def require_admission(
    db: sqlite3.Connection,
    proof: VerifiedAccount,
    policy: Rental,
    request: CreateRequest,
) -> None:
    """Check a separate acknowledgement without changing any existing obligation."""
    if unresolved(db):
        message = "Resolve outstanding creation uncertainty before spending again"
        raise StateError(message)
    targets = outstanding(db)
    review = request.exposure
    if not targets and review is None:
        return
    if review is None or review.acknowledged != review.current:
        message = "Acknowledge the current outstanding charges before spending"
        raise StateError(message)
    scope = review.current
    if (
        scope.observed != stamp(db)
        or scope.provider != proof.provider
        or scope.account_id != proof.account_id
        or scope.policy != policy
        or scope.quote != request.quote
    ):
        message = "Stale exposure acknowledgement for this rental"
        raise StateError(message)
    _check_targets(db, targets, review, proof)
