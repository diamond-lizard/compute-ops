#!/usr/bin/env python3
# Project one month of storage at the accepted or the current rate separately.
"""Both need a verified size; neither depends on the other or on a requested size."""

from typing import TYPE_CHECKING

from compute_ops.core.reports.report_cost_types import STORAGE_UNIT, Basis, Projection
from compute_ops.core.state.terms import VolumeTerms
from compute_ops.providers.base.provider_inventory import VolumeInfo
from compute_ops.providers.base.provider_rates import PublishedRate

if TYPE_CHECKING:
    from compute_ops.core.reports.report_types import ReportRow


def accepted_storage(row: ReportRow) -> Projection | None:
    """Project a month at the accepted price for a verified size."""
    quote, info = row.terms, row.observation
    if quote is None or not isinstance(quote.terms, VolumeTerms):
        return None
    if not isinstance(info, VolumeInfo) or info.size_gb is None:
        return None
    rate = quote.terms.price_per_gb_month
    if rate is None:
        return None
    return Projection(
        basis=Basis.ACCEPTED_STORAGE,
        currency=quote.currency,
        rate=rate,
        rate_unit=STORAGE_UNIT,
        size_gb=info.size_gb,
        amount=rate * info.size_gb,
    )


def current_storage(row: ReportRow) -> Projection | None:
    """Project a month at the provider's current per-GB-month rate."""
    info = row.observation
    if not isinstance(info, VolumeInfo) or info.size_gb is None:
        return None
    rate = info.storage_rate
    if not isinstance(rate, PublishedRate) or rate.unit != STORAGE_UNIT:
        return None
    return Projection(
        basis=Basis.CURRENT_STORAGE,
        currency=rate.currency,
        rate=rate.amount,
        rate_unit=rate.unit,
        size_gb=info.size_gb,
        amount=rate.amount * info.size_gb,
    )
