#!/usr/bin/env python3
# Estimate spend from accepted terms and live facts, never from current rates.
"""Unknown inputs give no estimate; a genuine zero rate gives a zero amount."""

from datetime import UTC, timedelta
from typing import TYPE_CHECKING

from compute_ops.core.reports.report_cost_types import (
    HOUR,
    TRANSFER_UNITS,
    Basis,
    Category,
    Estimate,
)
from compute_ops.core.state.terms import InstanceTerms
from compute_ops.providers.base.provider_inventory import InstanceInfo

if TYPE_CHECKING:
    from datetime import datetime

    from compute_ops.core.reports.report_types import ReportRow

MICROSECONDS_PER_HOUR = 3_600_000_000


def compute_estimate(row: ReportRow, now: datetime) -> Estimate | None:
    """Estimate compute since the live start at the accepted rate.

    Exact microsecond arithmetic on UTC instants, so a repeated local hour
    counts its real time. A start after the report time has accrued nothing
    and is shown as the report time, never as a reversed interval.
    """
    quote, info = row.terms, row.observation
    if quote is None or not isinstance(quote.terms, InstanceTerms):
        return None
    if not isinstance(info, InstanceInfo) or info.started_at is None:
        return None
    if (rate := quote.terms.hourly_rate) is None:  # damaged: unknown, never zero
        return None
    began = info.started_at
    first, last = began.astimezone(UTC), now.astimezone(UTC)
    elapsed = max(timedelta(0), last - first)
    micros = elapsed // timedelta(microseconds=1)
    return Estimate(
        category=Category.COMPUTE,
        basis=Basis.ACCEPTED_HOURLY,
        currency=quote.currency,
        rate=rate,
        rate_unit=HOUR,
        amount=rate * micros / MICROSECONDS_PER_HOUR,
        start=began if first <= last else now,
        end=now,
    )


def transfer_estimate(row: ReportRow, direction: Category) -> Estimate | None:
    """Estimate one direction from its accepted rate and its measured usage.

    The usage must be in the accepted rate's own supported unit; its own
    interval is the period. Nothing is converted, inferred or defaulted.
    """
    quote, info = row.terms, row.observation
    if quote is None or not isinstance(quote.terms, InstanceTerms):
        return None
    if not isinstance(info, InstanceInfo):
        return None
    inbound = direction is Category.INBOUND
    side = quote.terms.inbound if inbound else quote.terms.outbound
    usage = info.transfer_usage.inbound if inbound else info.transfer_usage.outbound
    if usage is None or side.rate is None or side.unit != usage.unit:
        return None
    if usage.unit not in TRANSFER_UNITS:
        return None
    return Estimate(
        category=direction,
        basis=Basis.ACCEPTED_TRANSFER,
        currency=quote.currency,
        rate=side.rate,
        rate_unit=usage.unit,
        amount=side.rate * usage.amount,
        start=usage.start,
        end=usage.end,
        usage=usage,
    )
