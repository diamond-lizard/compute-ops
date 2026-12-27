#!/usr/bin/env python3
# Validate one rental admission after recovery and before creating an operation.
"""Keep live workloads, uncertain creates and outstanding charges distinct."""

from typing import TYPE_CHECKING

from compute_ops.core.contradiction_text import refusals
from compute_ops.core.state.bindings import verify_account
from compute_ops.core.state.contradictory_records import contradictory_records
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.outstanding import Obligation, Target, outstanding
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import stamp
from compute_ops.core.state.unresolved_attempts import unresolved
from compute_ops.core.state.unseen_instances import unseen_instances
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.creation_request import CreateRequest
    from compute_ops.core.state.exposure import ExposureReview
    from compute_ops.core.state.rental import Rental
    from compute_ops.providers.base.verified_account import VerifiedAccount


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
    if found := contradictory_records(db):
        command = DEFAULT_TOOL_IDENTITY.command_name
        raise StateError(" ".join(refusals(found, command)))
    if unseen := unseen_instances(db):
        named = "; ".join(map(str, unseen))
        message = f"Never shown by the provider and may be billing: {named}"
        raise StateError(message)
    if open_attempts := unresolved(db):
        command = DEFAULT_TOOL_IDENTITY.command_name
        message = (
            "Resolve outstanding creation uncertainty before spending again: "
            f"'{command} forget --rental-attempt ATTEMPT' releases one after its "
            f"checks; unresolved: {', '.join(open_attempts)}"
        )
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
