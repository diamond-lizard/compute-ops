#!/usr/bin/env python3
# Supply the two assessments around the separate charge acknowledgement.
"""One-rental consent covers rates and uncertainty, not elapsed time or deletion."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.damaged_price import DAMAGED_PRICE
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.terms import InstanceTerms
from compute_ops.core.state.values import require_enum, required_price
from compute_ops.providers.base.identity import ResourceId, ResourceKind, nonempty_text

if TYPE_CHECKING:
    from decimal import Decimal

    from compute_ops.core.state.rental import Rental
    from compute_ops.core.state.terms import Quote
    from compute_ops.core.state.transactions import Stamp
    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(frozen=True, slots=True)
class Rate:
    """One comparable published price, including zero, in its original unit."""

    amount: Decimal
    currency: str
    unit: str

    def __post_init__(self) -> None:
        """Reject non-finite prices and missing units before comparing assessments."""
        required_price(self.amount)
        nonempty_text(self.currency, "currency")
        nonempty_text(self.unit, "rate unit")


def accepted_rate(quote: Quote) -> Rate | str:
    """Express the accepted price in its original unit, or say it is damaged."""
    terms = quote.terms
    if isinstance(terms, InstanceTerms):
        if terms.hourly_rate is None:
            return DAMAGED_PRICE
        return Rate(terms.hourly_rate, quote.currency, "hour")
    if terms.price_per_gb_month is None:
        return DAMAGED_PRICE
    return Rate(terms.price_per_gb_month, quote.currency, "GB-month")


@dataclass(frozen=True, slots=True)
class Exposure:
    """A survivor or inconclusive target after recovery, with None for unknown rate."""

    identity: ResourceId
    kind: ResourceKind
    presence: Presence
    rate: Rate | None

    def __post_init__(self) -> None:
        """Resolve confirmed absences locally before presenting outstanding charges."""
        require_enum(self.kind, ResourceKind)
        require_enum(self.presence, Presence)
        if self.presence is Presence.ABSENT:
            message = "A confirmed absence is not outstanding exposure"
            raise ValueError(message)


@dataclass(frozen=True, slots=True)
class ExposureScope:
    """Immutable comparison inputs for a single proposed rental and its risks."""

    observed: Stamp
    provider: str
    account_id: str
    policy: Rental
    quote: Quote
    targets: frozenset[Exposure]


@dataclass(frozen=True, slots=True)
class ExposureReview:
    """Fresh locked assessment and the scope deliberately accepted before recheck.

    Supply exact current rates or explicit unknowns after the final locked check.
    No interactive answer means no acknowledged scope. Ordinary rental consent
    never supplies it. Verify every other exposed account independently.
    """

    current: ExposureScope
    acknowledged: ExposureScope | None
    other_accounts: tuple[VerifiedAccount, ...] = ()
