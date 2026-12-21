#!/usr/bin/env python3
# Judge charge scope and well-formedness before any amount is used.
"""Decide whether one provider charge is well formed and belongs to a resource."""

import re
from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.providers.base.provider_ledger import to_utc

if TYPE_CHECKING:
    from compute_ops.providers.base.identity import ResourceId, ResourceKind
    from compute_ops.providers.base.provider_ledger import Charge

_CURRENCY = re.compile(r"[A-Z]{3}")


def scoped(charge: Charge, ref: ResourceId, kind: ResourceKind) -> bool:
    """Match the exact provider, native ID and resource kind."""
    return charge.ref == ref and charge.kind is kind


def normalized(charge: Charge) -> Charge | None:
    """Return the charge with UTC instants, or None when it is malformed.

    Accepts finite signed amounts and explicit currencies. Periods are ordered by
    instant, so a repeated local hour is never a point or reversed by accident.
    """
    try:
        start, end = to_utc(charge.start), to_utc(charge.end)
    except ValueError, OverflowError:
        return None
    if not (
        start <= end
        and charge.amount.is_finite()
        and _CURRENCY.fullmatch(charge.currency)
        and charge.category
        and charge.provider_record_id != ""
    ):
        return None
    if start is charge.start and end is charge.end:
        return charge
    return replace(charge, start=start, end=end)
