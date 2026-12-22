#!/usr/bin/env python3
# Commit the result of a fresh, complete assessment, never an individual repair.
"""Keep live assessment separate from transactional recovery completion."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.bindings import verify_account
from compute_ops.core.state.recovery import require_recovery
from compute_ops.core.state.recovery_checks import has_exposure, require_settled
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import Stamp, transaction
from compute_ops.core.state.values import checked_integer

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Hashable

    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(frozen=True, slots=True, kw_only=True)
class Assessment:
    """Injected reconciliation result; findings include identities, risks and terms.

    The caller classifies unknowns as blockers and sets complete only after all
    required inventories and target rechecks succeed under writer ownership.
    """

    observed: Stamp
    configured: frozenset[str]
    accounts: tuple[VerifiedAccount, ...]
    complete: bool
    blockers: frozenset[Hashable]
    findings: frozenset[Hashable]

    def identities(self) -> frozenset[tuple[str, str]]:
        """Compare account identities independently of observation time."""
        return frozenset((a.provider, a.account_id) for a in self.accounts)


def _verify_coverage(db: sqlite3.Connection, assessment: Assessment) -> None:
    bound = {row[0] for row in db.execute("SELECT provider FROM binding")}
    verified = {account.provider for account in assessment.accounts}
    if (
        assessment.complete is not True
        or assessment.blockers
        or not bound.issubset(assessment.configured)
        or verified != assessment.configured
        or len(verified) != len(assessment.accounts)
    ):
        message = "Recovery blocked or provider coverage incomplete"
        raise StateError(message)
    for account in assessment.accounts:
        if account.provider in bound:
            verify_account(db, account)


def _check_consent(current: Assessment, acknowledged: Assessment) -> None:
    if (
        acknowledged.observed != current.observed
        or acknowledged.identities() != current.identities()
        or acknowledged.findings != current.findings
    ):
        message = "Assessment changed after acknowledgement"
        raise StateError(message)


def complete_recovery(
    db: sqlite3.Connection,
    current: Assessment,
    at: int,
    *,
    acknowledged: Assessment | None = None,
) -> None:
    """Compare the fresh result with the exact assessment accepted by the operator."""
    checked_integer(at)
    with transaction(db, current.observed):
        require_recovery(db)
        require_settled(db)
        _verify_coverage(db, current)
        if has_exposure(db) and not current.findings:
            message = "Outstanding exposure missing from the assessment"
            raise StateError(message)
        if acknowledged is not None:
            _verify_coverage(db, acknowledged)
            _check_consent(current, acknowledged)
        elif current.findings:
            message = "Acknowledge the current recovery findings first"
            raise StateError(message)
        accepted_at = at if acknowledged is not None else None
        db.execute(
            "UPDATE restoration SET completed_at = ?, findings_ack_at = ? "
            "WHERE installation_id = ? AND completed_at IS NULL",
            (at, accepted_at, current.observed.installation_id),
        )
