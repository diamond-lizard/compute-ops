#!/usr/bin/env python3
# Record provider-validated quotes without converting unknown rates to zero.
"""Commercial terms for a single possible dispatch, not live billing data."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.core.state.values import checked_integer, require_enum, required_price
from compute_ops.providers.base.identity import ResourceKind, nonempty_text

if TYPE_CHECKING:
    from decimal import Decimal


class Applicability(StrEnum):
    """Explicit evidence for one direction of traffic."""

    PUBLISHED = "published"
    NOT_APPLICABLE = "not_applicable"


@dataclass(frozen=True, slots=True)
class Bandwidth:
    """One published rate and unit or explicit evidence of non-applicability."""

    mode: Applicability
    rate: Decimal | None = None
    unit: str | None = None

    def __post_init__(self) -> None:
        """Reject partially reported or contradictory bandwidth terms."""
        require_enum(self.mode, Applicability)
        if self.rate is not None:
            required_price(self.rate)
        if self.mode is Applicability.PUBLISHED:
            nonempty_text(self.unit, "bandwidth unit")
        elif self.rate is not None or self.unit is not None:
            message = "Invalid bandwidth applicability or unexpected terms"
            raise ValueError(message)


@dataclass(frozen=True, slots=True)
class InstanceTerms:
    """Cost for the requested disk allocation and both traffic directions."""

    disk_gb: int
    hourly_rate: Decimal | None  # None here or in a published rate: damaged
    inbound: Bandwidth
    outbound: Bandwidth

    def __post_init__(self) -> None:
        """Require complete instance terms, including both bandwidth directions."""
        checked_integer(self.disk_gb, minimum=1)
        if self.hourly_rate is not None:
            required_price(self.hourly_rate)
        if not all(isinstance(b, Bandwidth) for b in (self.inbound, self.outbound)):
            message = "Expected both bandwidth directions"
            raise TypeError(message)


@dataclass(frozen=True, slots=True)
class VolumeTerms:
    """Request size, rates, the machine asked and the ID the create reply named."""

    requested_gb: int
    price_per_gb_month: Decimal | None  # None: the saved value is damaged
    quoted_hourly: Decimal | None
    machine_id: int
    named_id: str | None = None  # the ID a create reply named, unproven

    def __post_init__(self) -> None:
        """Check the rates that are known; only a damaged record leaves one unknown."""
        checked_integer(self.requested_gb, minimum=1)
        prices = (self.price_per_gb_month, self.quoted_hourly)
        for price in (p for p in prices if p is not None):
            required_price(price)
        checked_integer(self.machine_id, minimum=1)


@dataclass(frozen=True, slots=True)
class Quote:
    """The exact accepted offer, including zero-priced terms."""

    handle: str
    currency: str
    terms: InstanceTerms | VolumeTerms

    def __post_init__(self) -> None:
        """Preserve the opaque offer handle and comparable currency."""
        nonempty_text(self.handle, "offer handle")
        nonempty_text(self.currency, "currency")

    @property
    def kind(self) -> ResourceKind:
        """Derive the kind from the terms, never from a second input."""
        if isinstance(self.terms, VolumeTerms):
            return ResourceKind.VOLUME
        return ResourceKind.INSTANCE
