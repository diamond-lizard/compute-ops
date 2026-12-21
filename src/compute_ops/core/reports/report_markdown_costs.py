#!/usr/bin/env python3
# Spell the typed cost projection as markdown table cells.
"""A dash means no applicable or known fact; rates say when they are unknown."""

from typing import TYPE_CHECKING

from compute_ops.core.reports.report_cost_types import Category
from compute_ops.providers.base.provider_rates import PublishedRate

if TYPE_CHECKING:
    from decimal import Decimal

    from compute_ops.core.reports.report_cost_rows import RowCosts
    from compute_ops.core.reports.report_cost_types import Estimate, Projection
    from compute_ops.providers.base.provider_rates import ObservedRate

COST_HEADS = (
    "Est. so far",
    "Est. inbound",
    "Est. outbound",
    "Monthly (accepted)",
    "Current compute",
    "Current inbound",
    "Current outbound",
    "Current storage",
    "Monthly (current)",
)


def priced(amount: Decimal, unit: str, currency: str) -> str:
    """Return a rate as amount per unit in its currency."""
    return f"{amount}/{unit} {currency}"


def rate_text(rate: ObservedRate) -> str:
    """Return a published rate with its unit, or why there is none."""
    if isinstance(rate, PublishedRate):
        return priced(rate.amount, rate.unit, rate.currency)
    return rate.value.replace("_", " ")


def _rate(costs: RowCosts, category: Category) -> str | None:
    found = costs.rates.get(category)
    return None if found is None else rate_text(found)


def _amount(found: Estimate | Projection | None) -> str | None:
    return None if found is None else f"{found.amount} {found.currency}"


def cost_cells(costs: RowCosts | None) -> tuple[str | None, ...]:
    """Return one cell per cost column; all missing for an ineligible row."""
    if costs is None:
        return (None,) * len(COST_HEADS)
    return (
        _amount(costs.compute),
        _amount(costs.inbound),
        _amount(costs.outbound),
        _amount(costs.accepted_storage),
        _rate(costs, Category.COMPUTE),
        _rate(costs, Category.INBOUND),
        _rate(costs, Category.OUTBOUND),
        _rate(costs, Category.STORAGE),
        _amount(costs.current_storage),
    )
