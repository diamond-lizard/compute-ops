#!/usr/bin/env python3
# Supply explicit preview and post-prompt evidence in rental admission tests.
"""Isolated evidence for charge acknowledgement, not ordinary rental consent."""

from dataclasses import replace
from decimal import Decimal
from typing import TYPE_CHECKING, Final

from attempt_support import INSTANCE, POLICY, prepared
from deletion_support import DISK, LIVE, Ledger
from state_support import ACCOUNT, new_id, observed

from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.dispatch import start_rental
from compute_ops.core.state.exposure import (
    Exposure,
    ExposureReview,
    ExposureScope,
    Rate,
)

if TYPE_CHECKING:
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.state.rental import Rental

UNKNOWN: Final = Exposure(LIVE.identity, LIVE.kind, Presence.UNKNOWN, None)
SURVIVOR: Final = Exposure(
    DISK.identity,
    DISK.kind,
    Presence.LIVE,
    Rate(Decimal("0.09"), "USD", "GB-month"),
)


def review(
    ledger: Ledger,
    *targets: Exposure,
    policy: Rental = POLICY,
) -> ExposureReview:
    """Record a positive answer after a matching locked reassessment."""
    scope = ExposureScope(
        observed(ledger.path),
        ACCOUNT.provider,
        ACCOUNT.account_id,
        policy,
        INSTANCE,
        frozenset(targets),
    )
    return ExposureReview(scope, scope)


def rent(
    ledger: Ledger,
    exposure: ExposureReview | None,
    policy: Rental = POLICY,
) -> Attempt:
    """Attempt a new rental without resuming or deleting any other resource."""
    request = replace(prepared(INSTANCE), exposure=exposure)
    with ledger.write() as db:
        return start_rental(new_id(db), ACCOUNT, policy, request, 45)
