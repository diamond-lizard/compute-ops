#!/usr/bin/env python3
# Define the per-row cost facts and comparable totals that report formats share.
"""A missing fact is None, never zero; totals say what they leave out."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping
    from decimal import Decimal

    from compute_ops.core.reports.report_cost_types import (
        Basis,
        Category,
        Estimate,
        Projection,
    )
    from compute_ops.providers.base.provider_rates import ObservedRate


@dataclass(frozen=True, slots=True, kw_only=True)
class RowCosts:
    """Every cost fact of one owned, recorded row; missing stays None."""

    rates: Mapping[Category, ObservedRate]
    compute: Estimate | None = None
    inbound: Estimate | None = None
    outbound: Estimate | None = None
    accepted_storage: Projection | None = None
    current_storage: Projection | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class CostTotal:
    """Comparable monthly storage projections of one basis and currency.

    ``missing`` counts recorded volumes without a comparable projection, so a
    nonzero value means the total is partial.
    """

    basis: Basis
    currency: str
    horizon: str
    amount: Decimal
    included: int
    missing: int

    @property
    def partial(self) -> bool:
        """Whether some recorded volume contributed nothing comparable."""
        return self.missing > 0
