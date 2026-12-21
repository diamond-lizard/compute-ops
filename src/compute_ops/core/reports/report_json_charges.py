#!/usr/bin/env python3
# Spell reported charges and requested windows as JSON without any arithmetic.
"""Amounts are decimal strings; no record is never a zero and nothing is summed."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified

if TYPE_CHECKING:
    from compute_ops.core.reports.report_charge_types import (
        ReportCharges,
        ReportedCharge,
    )
    from compute_ops.providers.base.provider_ledger import ChargeWindow


def window_object(window: ChargeWindow | None) -> dict[str, str] | None:
    """Return a half-open UTC window, or null when none is known."""
    if window is None:
        return None
    return {"start": window.start.isoformat(), "end": window.end.isoformat()}


def _record(item: ReportedCharge) -> dict[str, object]:
    charge = item.charge
    return {
        "source": item.source.value,
        "kind": charge.kind.value,
        "id": qualified(charge.ref),
        "category": charge.category,
        "currency": charge.currency,
        "amount": str(charge.amount),
        "from": charge.start.isoformat(),
        "to": charge.end.isoformat(),
        "provider_record_id": charge.provider_record_id,
    }


def charges_object(found: ReportCharges | None) -> dict[str, object] | None:
    """Return a row's attributed records, or null when charges do not apply."""
    if found is None:
        return None
    return {
        "records": [_record(item) for item in found.records],
        "coverage": window_object(found.coverage),
        "partial": found.partial,
    }
