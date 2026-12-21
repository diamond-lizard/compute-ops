#!/usr/bin/env python3
# Group inventory gaps and billing coverage without inventing counts or absence.
"""A provider-wide fault is reported once, never again for each of its kinds."""

from collections import Counter
from typing import TYPE_CHECKING

from compute_ops.core.reports.inventory_results import Coverage, Fault, Reason
from compute_ops.core.reports.report_billing_types import BillingCoverage, BillingState
from compute_ops.core.reports.report_rows import listed, records_by_key
from compute_ops.core.reports.report_types import ProviderProblem
from compute_ops.core.reports.resource_keys import kinds
from compute_ops.core.state.operation_probe import Liveness

if TYPE_CHECKING:
    from collections.abc import Container, Iterator, Sequence

    from compute_ops.core.reports.inventory_results import (
        AccountInventory,
        ProviderInventory,
    )
    from compute_ops.core.reports.report_types import ReportRow
    from compute_ops.core.state.snapshots import ReportEvidence
    from compute_ops.providers.base.identity import ResourceKind


_UNAVAILABLE = Fault(Reason.UNAVAILABLE)


def _problem(
    name: str, kind: ResourceKind | None, coverage: Coverage, fault: Fault | None
) -> ProviderProblem:
    if fault is None:
        return ProviderProblem(name, kind, coverage, None, None)
    return ProviderProblem(name, kind, coverage, fault.reason, fault.cause)


def _of(
    provider: ProviderInventory, recorded: Container[tuple[str, ResourceKind]]
) -> Iterator[ProviderProblem]:
    if provider.fault is not None:
        yield _problem(provider.name, None, Coverage.FAILED, provider.fault)
        return
    for kind, result in kinds(provider):
        if result.coverage in (Coverage.PARTIAL, Coverage.FAILED):
            yield _problem(provider.name, kind, result.coverage, result.fault)
        elif (
            result.coverage is Coverage.UNSUPPORTED
            and (provider.name, kind) in recorded
        ):
            yield _problem(provider.name, kind, result.coverage, _UNAVAILABLE)


def evidenced(evidence: ReportEvidence) -> tuple[str, ...]:
    """Name providers that local state binds, records or is working for."""
    names = [name for name, _ in evidence.bindings]
    names += [item.target.identity.provider for item in evidence.inventory.resources]
    names += [
        item.work.outcome.provider
        for item in evidence.operations
        if item.liveness is not Liveness.TERMINAL
    ]
    return tuple(sorted(set(names)))


def missing_scopes(inventory: AccountInventory) -> tuple[str, ...]:
    """Evidenced providers that were never given a source to list."""
    named = {provider.name for provider in inventory.providers}
    return tuple(name for name in evidenced(inventory.evidence) if name not in named)


def provider_errors(
    inventory: AccountInventory, missing: Sequence[str]
) -> tuple[ProviderProblem, ...]:
    """List gaps; a provider without a source is unavailable, never empty."""
    unlisted = (_problem(name, None, Coverage.FAILED, _UNAVAILABLE) for name in missing)
    held = {(provider, kind) for provider, kind, _ in records_by_key(inventory)}
    found = (item for p in inventory.providers for item in _of(p, held))
    return (*found, *unlisted)


def billing_coverage(
    inventory: AccountInventory, missing: Sequence[str], rows: Sequence[ReportRow]
) -> tuple[BillingCoverage, ...]:
    """Ordinary status: no ledger asked; no listing means unavailable, not zero."""
    eligible = Counter(row.ref.provider for row in rows if row.owned and row.recorded)
    out = [
        BillingCoverage(p.name, BillingState.UNAVAILABLE, None)
        for p in inventory.providers
        if not listed(p)
    ]
    out += [BillingCoverage(n, BillingState.UNAVAILABLE, None) for n in missing]
    out += [
        BillingCoverage(p.name, BillingState.NOT_REQUESTED, eligible[p.name])
        for p in inventory.providers
        if listed(p) and eligible[p.name]
    ]
    return tuple(out)
