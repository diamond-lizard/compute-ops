#!/usr/bin/env python3
# Gather every cost fact of a report row into one typed projection.
"""Only owned, recorded rows have costs; others have none, never zeros."""

from decimal import Decimal
from typing import TYPE_CHECKING

from compute_ops.core.reports.report_cost_rows import CostTotal, RowCosts
from compute_ops.core.reports.report_cost_types import MONTH, Category
from compute_ops.core.reports.report_estimates import (
    compute_estimate,
    transfer_estimate,
)
from compute_ops.core.reports.report_projections import (
    accepted_storage,
    current_storage,
)
from compute_ops.providers.base.provider_inventory import VolumeInfo

if TYPE_CHECKING:
    from collections.abc import Iterable
    from datetime import datetime

    from compute_ops.core.reports.report_cost_types import Basis, Projection
    from compute_ops.core.reports.report_types import ReportRow


def eligible(row: ReportRow) -> bool:
    """Whether the row may show any financial fact at all."""
    return row.owned and row.recorded


def row_costs(row: ReportRow, now: datetime) -> RowCosts | None:
    """Return the row's costs, or None for a foreign or unrecorded row."""
    if not eligible(row):
        return None
    info = row.observation
    if isinstance(info, VolumeInfo):
        return RowCosts(
            rates={Category.STORAGE: info.storage_rate},
            accepted_storage=accepted_storage(row),
            current_storage=current_storage(row),
        )
    return RowCosts(
        rates={
            Category.COMPUTE: info.compute_rate,
            Category.INBOUND: info.bandwidth.inbound,
            Category.OUTBOUND: info.bandwidth.outbound,
        },
        compute=compute_estimate(row, now),
        inbound=transfer_estimate(row, Category.INBOUND),
        outbound=transfer_estimate(row, Category.OUTBOUND),
    )


def _add(
    sums: dict[tuple[Basis, str], tuple[Decimal, int]], found: Projection | None
) -> None:
    if found is not None:
        total, count = sums.get((found.basis, found.currency), (Decimal(0), 0))
        sums[(found.basis, found.currency)] = (total + found.amount, count + 1)


def storage_totals(costs: Iterable[RowCosts | None]) -> tuple[CostTotal, ...]:
    """Sum monthly storage projections per basis and currency across volumes.

    Accepted and current amounts, and different currencies, are never added.
    A group exists only with evidence; ``missing`` counts recorded volumes
    that contributed nothing to it, such as an unknown size.
    """
    sums: dict[tuple[Basis, str], tuple[Decimal, int]] = {}
    volumes = 0
    for held in costs:
        if held is None or Category.STORAGE not in held.rates:
            continue
        volumes += 1
        _add(sums, held.accepted_storage)
        _add(sums, held.current_storage)
    return tuple(
        CostTotal(
            basis=basis,
            currency=currency,
            horizon=MONTH,
            amount=total,
            included=count,
            missing=volumes - count,
        )
        for (basis, currency), (total, count) in sorted(sums.items())
    )
