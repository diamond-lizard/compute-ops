#!/usr/bin/env python3
# Describe billing coverage and the explicit request for a rolling charge window.
"""Ordinary reports request no ledger; unknown counts stay unknown."""

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.providers.base.provider_ledger import ChargeWindow

if TYPE_CHECKING:
    from compute_ops.providers.base.identity import ResourceId, ResourceKind
    from compute_ops.providers.base.provider_failures import FailureCause


class BillingState(StrEnum):
    """How far charges could be attributed to eligible resources."""

    NOT_REQUESTED = "not_requested"
    UNSUPPORTED = "unsupported"
    AVAILABLE = "available"
    PARTIAL = "partial"
    UNAVAILABLE = "unavailable"
    FAILED = "failed"


_INCOMPLETE = (BillingState.PARTIAL, BillingState.UNAVAILABLE, BillingState.FAILED)


@dataclass(frozen=True, slots=True)
class BillingCoverage:
    """Retrieval state for one provider or one resource of it.

    ``eligible`` None means not knowable. A resource entry names ``kind`` and
    ``ref``; ``covered`` is only the interval that evidence proves, and
    ``cause`` is a classified failure, never provider text. ``none_listed``
    says a whole read of the provider's list showed nothing for the resource.
    """

    provider: str
    state: BillingState
    eligible: int | None
    kind: ResourceKind | None = field(default=None, kw_only=True)
    ref: ResourceId | None = field(default=None, kw_only=True)
    covered: ChargeWindow | None = field(default=None, kw_only=True)
    cause: FailureCause | None = field(default=None, kw_only=True)
    none_listed: bool = field(default=False, kw_only=True)

    @property
    def incomplete(self) -> bool:
        """Whether an explicitly requested lookup could not be completed."""
        return self.state in _INCOMPLETE


@dataclass(frozen=True, slots=True, kw_only=True)
class ChargeRequest:
    """An explicit request for the rolling window of consecutive 24-hour periods.

    The window ends at ``now`` (exclusive) and starts exactly ``lookback_days``
    earlier (inclusive); it is validated when the request is created.
    """

    now: datetime
    lookback_days: int
    window: ChargeWindow = field(init=False)

    def __post_init__(self) -> None:
        """Refuse a naive time, a non-integer or non-positive span, or overflow."""
        days = self.lookback_days
        if type(days) is not int or days < 1:
            message = "Expected a positive whole number of lookback days"
            raise ValueError(message)
        if self.now.utcoffset() is None:
            message = "Expected a timezone-aware report time"
            raise ValueError(message)
        try:
            end = self.now.astimezone(UTC)
            start = end - timedelta(days=days)
        except OverflowError:
            message = "Lookback window is outside the supported time range"
            raise ValueError(message) from None
        object.__setattr__(self, "window", ChargeWindow(start=start, end=end))
