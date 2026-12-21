#!/usr/bin/env python3
# Attach attributable charges to eligible rows and state how far they are known.
"""No ledger is read without a request, and only for verified, recorded rows."""

from typing import TYPE_CHECKING

from compute_ops.core.reports.inventory_types import InventorySource
from compute_ops.core.reports.report_billing_reads import resource, shown
from compute_ops.core.reports.report_billing_types import BillingCoverage, BillingState
from compute_ops.core.reports.report_links import proofs_of
from compute_ops.core.reports.report_rows import listed

if TYPE_CHECKING:
    from collections.abc import Sequence

    from compute_ops.core.reports.inventory_results import AccountInventory, Scope
    from compute_ops.core.reports.inventory_types import ChargeReader
    from compute_ops.core.reports.report_billing_types import ChargeRequest
    from compute_ops.core.reports.report_types import ReportRow

type Mode = ChargeReader | BillingState


def _modes(found: AccountInventory, scopes: Sequence[Scope]) -> dict[str, Mode]:
    """Per listed provider: a reader, or why charges cannot be requested of it."""
    proofs = proofs_of(found.providers)
    reads = {s.name: s.read_charges for s in scopes if isinstance(s, InventorySource)}
    out: dict[str, Mode] = {}
    for provider in found.providers:
        read = reads.get(provider.name)
        if provider.name not in proofs:
            out[provider.name] = BillingState.UNAVAILABLE
        else:
            out[provider.name] = BillingState.UNSUPPORTED if read is None else read
    return out


def billed(
    found: AccountInventory,
    missing: Sequence[str],
    rows: Sequence[ReportRow],
    scopes: Sequence[Scope],
    request: ChargeRequest | None,
) -> tuple[tuple[ReportRow, ...], tuple[BillingCoverage, ...]]:
    """Read each eligible resource's ledger at most once, only on request.

    Eligible means owned, recorded and listed by a provider whose account was
    verified against its binding. A failing resource never stops another.
    Providers without a reader get one entry counting their eligible rows.
    """
    window = None if request is None else request.window
    modes = {} if window is None else _modes(found, scopes)
    entries = [
        BillingCoverage(p.name, BillingState.UNAVAILABLE, None)
        for p in found.providers
        if not listed(p)
    ]
    entries += [BillingCoverage(n, BillingState.UNAVAILABLE, None) for n in missing]
    out = list(rows)
    counted: dict[str, tuple[BillingState, int]] = {}
    for index, row in enumerate(rows):
        if not (row.owned and row.recorded):
            continue
        name = row.ref.provider
        mode = BillingState.NOT_REQUESTED if window is None else modes[name]
        if isinstance(mode, BillingState):
            state, count = counted.get(name, (mode, 0))
            counted[name] = (state, count + 1)
            out[index] = shown(row, None, window)
        elif window is not None:
            out[index], entry = resource(row, mode, window)
            entries.append(entry)
    entries += [BillingCoverage(n, s, c) for n, (s, c) in counted.items()]
    return tuple(out), tuple(entries)
