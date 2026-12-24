#!/usr/bin/env python3
# Name what one read of an instance reported about the terms it runs under.
"""Provider-neutral; an absent value was missing or could not be read."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable
    from decimal import Decimal

    from compute_ops.providers.base.provider_rates import PublishedRate


@dataclass(frozen=True, slots=True)
class ReportedTerms:
    """The hourly price with its currency, and the allocated disk, as reported."""

    hourly: PublishedRate | None = None
    disk_gb: Decimal | None = None


# Told what each read of one instance reported; it never raises for any value.
type Report = Callable[[ReportedTerms], None]
