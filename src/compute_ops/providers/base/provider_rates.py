"""Rate observations preserve the difference between no charge and no evidence."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.providers.base.identity import nonempty_text

if TYPE_CHECKING:
    from decimal import Decimal


class RateAvailability(StrEnum):
    """Explicit reason a rate has no published amount."""

    NOT_APPLICABLE = "not_applicable"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True, kw_only=True)
class PublishedRate:
    """Amount in the stated currency per unit, including a valid zero."""

    amount: Decimal
    currency: str
    unit: str

    def __post_init__(self) -> None:
        """Do not admit a non-finite, negative or unitless rate."""
        if not self.amount.is_finite() or self.amount < 0:
            message = "Expected a finite nonnegative rate"
            raise ValueError(message)
        nonempty_text(self.currency, "rate currency")
        nonempty_text(self.unit, "rate unit")


type ObservedRate = PublishedRate | RateAvailability


@dataclass(frozen=True, slots=True, kw_only=True)
class BandwidthRates:
    """Rate evidence for the two transfer directions, without inferred zeros."""

    inbound: ObservedRate = RateAvailability.UNKNOWN
    outbound: ObservedRate = RateAvailability.UNKNOWN
