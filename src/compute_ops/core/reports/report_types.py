#!/usr/bin/env python3
# Define the neutral result of one account-wide report for every renderer.
"""Plain values only: nothing here reads state, contacts a provider or renders."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.reports.inventory_results import Coverage, Reason
    from compute_ops.core.reports.issues import Issue
    from compute_ops.core.reports.report_billing_types import BillingCoverage
    from compute_ops.core.reports.report_charge_types import ReportCharges
    from compute_ops.core.reports.report_connection import ReportConnection
    from compute_ops.core.reports.report_operation_types import OperationRow
    from compute_ops.core.state.resources import Resource
    from compute_ops.core.state.terms import Quote
    from compute_ops.providers.base.identity import ResourceId, ResourceKind
    from compute_ops.providers.base.provider_failures import FailureCause
    from compute_ops.providers.base.provider_inventory import InstanceInfo, VolumeInfo
    from compute_ops.providers.base.provider_ledger import ChargeWindow

INCOMPLETE_EXIT = 3
ISSUES_EXIT = 4


@dataclass(frozen=True, slots=True)
class ReportRow:
    """One live resource; ``owned`` is a recognised label, ``recorded`` a record.

    ``terms`` and ``charges`` need a record; ``connection`` needs ownership too.
    The whole observation is kept so current rates stay apart from accepted terms.
    """

    kind: ResourceKind
    ref: ResourceId
    label: str | None
    owned: bool
    recorded: bool
    observation: InstanceInfo | VolumeInfo
    resource: Resource | None = None
    terms: Quote | None = None
    connection: ReportConnection | None = None
    charges: ReportCharges | None = None


@dataclass(frozen=True, slots=True)
class ForeignRows:
    """Resources with neither this tool's label nor a record at a listed provider.

    ``count`` covers only what was observed; ``partial`` says a kind of that
    provider was incomplete or failed. ``rows`` is empty unless requested.
    """

    provider: str
    count: int
    partial: bool
    rows: tuple[ReportRow, ...]


@dataclass(frozen=True, slots=True)
class ProviderProblem:
    """A sanitized inventory gap; ``kind`` None means the whole provider."""

    provider: str
    kind: ResourceKind | None
    coverage: Coverage
    reason: Reason | None
    cause: FailureCause | None


@dataclass(frozen=True, slots=True)
class Report:
    """Everything one observation established, for human and structured output."""

    root: Path
    resources: tuple[ReportRow, ...]
    other_resources: tuple[ForeignRows, ...]
    operations: tuple[OperationRow, ...]
    issues: tuple[Issue, ...]
    provider_errors: tuple[ProviderProblem, ...]
    billing_coverage: tuple[BillingCoverage, ...]
    charge_window: ChargeWindow | None = None
    unsighted: tuple[str, ...] = ()

    @property
    def status_exit(self) -> int:
        """Incomplete inventory or requested charges is 3; issues alone never fail."""
        asked = self.charge_window is not None
        gap = asked and any(item.incomplete for item in self.billing_coverage)
        return INCOMPLETE_EXIT if self.provider_errors or gap else 0

    @property
    def reconcile_exit(self) -> int:
        """Incomplete inventory takes precedence over issues."""
        if self.provider_errors:
            return INCOMPLETE_EXIT
        return ISSUES_EXIT if self.issues else 0
