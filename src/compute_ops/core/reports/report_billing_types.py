#!/usr/bin/env python3
# Describe billing coverage in the neutral report without implying a ledger read.
"""Ordinary reports request no ledger; unknown counts stay unknown."""

from dataclasses import dataclass
from enum import StrEnum


class BillingState(StrEnum):
    """How far charges could be attributed to eligible resources."""

    NOT_REQUESTED = "not_requested"
    UNSUPPORTED = "unsupported"
    AVAILABLE = "available"
    PARTIAL = "partial"
    UNAVAILABLE = "unavailable"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class BillingCoverage:
    """Retrieval state for one provider; ``eligible`` None means not knowable."""

    provider: str
    state: BillingState
    eligible: int | None
