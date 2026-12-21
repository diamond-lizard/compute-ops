#!/usr/bin/env python3
# Derive the provable window and completeness of a charge lookup.
"""Intersect declared ledger coverage with the request and judge completeness."""

from typing import TYPE_CHECKING

from compute_ops.providers.base.provider_ledger import LedgerCoverage

if TYPE_CHECKING:
    from compute_ops.providers.base.provider_ledger import ChargeLedger, ChargeWindow


def assess_coverage(
    ledger: ChargeLedger | None, window: ChargeWindow | None, *, clean: bool
) -> tuple[ChargeWindow | None, bool]:
    """Return the proven interval and whether amounts may be incomplete.

    AVAILABLE without a declared interval proves the whole window; any declared
    interval is intersected with the request. Complete only when an available
    ledger proves the whole window and nothing was withheld.
    """
    if ledger is None or window is None:
        return None, True
    covered = ledger.covered
    if covered is None and ledger.coverage is LedgerCoverage.AVAILABLE:
        covered = window
    proven = None if covered is None else covered.intersect(window)
    available = ledger.coverage is LedgerCoverage.AVAILABLE
    return proven, not (clean and available and proven == window)
