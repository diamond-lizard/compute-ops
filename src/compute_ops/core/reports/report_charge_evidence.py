#!/usr/bin/env python3
# Combine incidental and ledger charges without inferring zero.
"""Combine incidental and ledger charges for one resource without inferring zero."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.reports.report_charge_conflicts import resolve
from compute_ops.core.reports.report_charge_coverage import assess_coverage
from compute_ops.core.reports.report_charge_types import (
    ChargeSource,
    ReportCharges,
    ReportedCharge,
)
from compute_ops.core.reports.report_charge_validity import normalized, scoped
from compute_ops.providers.base.provider_ledger import Placement

if TYPE_CHECKING:
    from collections.abc import Sequence

    from compute_ops.providers.base.identity import ResourceId, ResourceKind
    from compute_ops.providers.base.provider_ledger import (
        Charge,
        ChargeLedger,
        ChargeWindow,
    )


@dataclass(frozen=True, slots=True)
class _Scope:
    """One resource and the optional window that its charges are judged against."""

    ref: ResourceId
    kind: ResourceKind
    window: ChargeWindow | None

    def admit(self, charge: Charge, source: ChargeSource) -> tuple[Charge | None, bool]:
        """Return the UTC charge to keep, and whether a fault undermines coverage."""
        if not scoped(charge, self.ref, self.kind):
            return None, source is ChargeSource.LEDGER
        usable = normalized(charge)
        if usable is None:
            return None, True
        if self.window is None:
            return usable, False
        placement = self.window.place(usable.start, usable.end)
        if placement is Placement.INSIDE:
            return usable, False
        return None, placement is Placement.STRADDLING


def _screen(
    scope: _Scope,
    charges: Sequence[Charge],
    source: ChargeSource,
    sink: list[ReportedCharge],
) -> bool:
    """Append eligible records to the sink; return False when a fault was seen."""
    clean = True
    for charge in charges:
        kept, fault = scope.admit(charge, source)
        clean = clean and not fault
        if kept is not None:
            sink.append(ReportedCharge(charge=kept, source=source))
    return clean


def charge_evidence(
    ref: ResourceId,
    kind: ResourceKind,
    incidental: tuple[Charge, ...],
    ledger: ChargeLedger | None,
    window: ChargeWindow | None,
) -> ReportCharges | None:
    """Return reported charges, or None when neither source concerns this resource.

    Without a window only incidental facts are shown, never as complete. A
    ledger's counted period, where it has one, replaces the requested window.
    """
    if window is None:
        ledger = None
    elif ledger is not None and ledger.counted is not None:
        window = ledger.counted
    if ledger is None and not any(scoped(c, ref, kind) for c in incidental):
        return None
    kept: list[ReportedCharge] = []
    scope = _Scope(ref, kind, window)
    clean = _screen(scope, incidental, ChargeSource.INCIDENTAL, kept)
    if ledger is not None:
        clean = _screen(scope, ledger.charges, ChargeSource.LEDGER, kept) and clean
    records, unconflicted = resolve(kept)
    coverage, partial = assess_coverage(ledger, window, clean=clean and unconflicted)
    return ReportCharges(records=records, coverage=coverage, partial=partial)
