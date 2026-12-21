#!/usr/bin/env python3
# Estimate spend from accepted terms and live facts, never from current rates.
"""Unknown inputs give no estimate; a genuine zero rate gives a zero amount."""

from datetime import timedelta
from typing import TYPE_CHECKING

from compute_ops.core.state.terms import InstanceTerms, VolumeTerms
from compute_ops.providers.base.provider_inventory import InstanceInfo, VolumeInfo

if TYPE_CHECKING:
    from datetime import datetime

    from compute_ops.core.reports.report_types import ReportRow

MICROSECONDS_PER_HOUR = 3_600_000_000


def compute_estimate(row: ReportRow, now: datetime) -> dict[str, object] | None:
    """Estimate compute since the live start at the accepted rate.

    Exact microsecond arithmetic; a start in the future counts as no time.
    """
    quote, info = row.terms, row.observation
    if quote is None or not isinstance(quote.terms, InstanceTerms):
        return None
    if not isinstance(info, InstanceInfo) or info.started_at is None:
        return None
    elapsed = max(timedelta(0), now - info.started_at)
    micros = elapsed // timedelta(microseconds=1)
    amount = quote.terms.hourly_rate * micros / MICROSECONDS_PER_HOUR
    return {
        "basis": "accepted_hourly_rate",
        "scope": "instance compute only",
        "currency": quote.currency,
        "from": info.started_at.isoformat(),
        "to": now.isoformat(),
        "amount": str(amount),
    }


def storage_projection(row: ReportRow) -> dict[str, object] | None:
    """Project one month of storage at the accepted rate for a verified size."""
    quote, info = row.terms, row.observation
    if quote is None or not isinstance(quote.terms, VolumeTerms):
        return None
    if not isinstance(info, VolumeInfo) or info.size_gb is None:
        return None
    return {
        "basis": "accepted_price_per_gb_month",
        "horizon": "month",
        "currency": quote.currency,
        "size_gb": info.size_gb,
        "amount": str(quote.terms.price_per_gb_month * info.size_gb),
    }
