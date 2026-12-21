#!/usr/bin/env python3
# Spell the typed cost projection as JSON without adding any arithmetic.
"""Amounts are decimal strings; missing facts are null, a zero stays zero."""

from typing import TYPE_CHECKING

from compute_ops.core.reports.report_cost_types import SCOPES, Category
from compute_ops.core.reports.report_json_terms import rate_object

if TYPE_CHECKING:
    from compute_ops.core.reports.report_cost_rows import CostTotal, RowCosts
    from compute_ops.core.reports.report_cost_types import Estimate, Projection


def estimate_object(found: Estimate | None) -> dict[str, object] | None:
    """Return a historical estimate with its basis, rate, usage and period."""
    if found is None:
        return None
    usage = found.usage
    return {
        "category": found.category.value,
        "basis": found.basis.value,
        "scope": SCOPES[found.category],
        "currency": found.currency,
        "rate": str(found.rate),
        "rate_unit": found.rate_unit,
        "usage": None
        if usage is None
        else {"amount": str(usage.amount), "unit": usage.unit},
        "from": found.start.isoformat(),
        "to": found.end.isoformat(),
        "amount": str(found.amount),
    }


def projection_object(found: Projection | None) -> dict[str, object] | None:
    """Return a monthly storage projection with its basis, rate and size."""
    if found is None:
        return None
    return {
        "category": Category.STORAGE.value,
        "basis": found.basis.value,
        "scope": SCOPES[Category.STORAGE],
        "horizon": found.horizon,
        "currency": found.currency,
        "rate": str(found.rate),
        "rate_unit": found.rate_unit,
        "size_gb": found.size_gb,
        "amount": str(found.amount),
    }


def rates_object(costs: RowCosts | None) -> dict[str, object] | None:
    """Return the current rates by category, or null for an ineligible row."""
    if costs is None:
        return None
    return {name.value: rate_object(rate) for name, rate in costs.rates.items()}


def transfers_object(costs: RowCosts | None) -> dict[str, object] | None:
    """Return the per-direction transfer estimates, or null if ineligible."""
    if costs is None:
        return None
    return {
        "inbound": estimate_object(costs.inbound),
        "outbound": estimate_object(costs.outbound),
    }


def total_object(total: CostTotal) -> dict[str, object]:
    """Return one comparable total with the coverage it lacks."""
    return {
        "category": Category.STORAGE.value,
        "basis": total.basis.value,
        "horizon": total.horizon,
        "currency": total.currency,
        "amount": str(total.amount),
        "included": total.included,
        "missing": total.missing,
        "partial": total.partial,
    }
