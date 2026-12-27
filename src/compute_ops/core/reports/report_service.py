#!/usr/bin/env python3
# Build one neutral account-wide report from a bracketed inventory.
"""Outside reads are rechecked against the captured frame; nothing is printed."""

from typing import TYPE_CHECKING

from compute_ops.core.reports.contradiction_issues import contradiction_issues
from compute_ops.core.reports.inventory_service import collect_inventory
from compute_ops.core.reports.operation_issues import operation_issues
from compute_ops.core.reports.report_billing import billed
from compute_ops.core.reports.report_links import linked, proofs_of
from compute_ops.core.reports.report_operations import active_operations
from compute_ops.core.reports.report_problems import missing_scopes, provider_errors
from compute_ops.core.reports.report_recovery import (
    recovery_notice,
    resolution_rows,
    with_history,
)
from compute_ops.core.reports.report_recovery_types import RecoveryReport
from compute_ops.core.reports.report_rows import (
    foreign_rows,
    provider_rows,
    records_by_key,
)
from compute_ops.core.reports.report_terms import with_terms
from compute_ops.core.reports.resource_issues import resource_issues
from compute_ops.core.reports.returned_issues import returned_issues
from compute_ops.core.state.operation_probe import probe
from compute_ops.core.state.snapshots import observe

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from compute_ops.core.reports.inventory_results import Scope
    from compute_ops.core.reports.report_billing_types import ChargeRequest
    from compute_ops.core.reports.report_links import ConnectionSetup
    from compute_ops.core.state.operation_probe import LockProbe
    from compute_ops.core.tool_identity import ToolIdentity


def build_report(  # noqa: PLR0913
    root: Path,
    scopes: Sequence[Scope],
    tool: ToolIdentity,
    *,
    show_all: bool = False,
    connections: ConnectionSetup | None = None,
    probe_lock: LockProbe = probe,
    charges: ChargeRequest | None = None,
) -> RecoveryReport:
    """Observe every scope once; project resources, other-row counts and gaps.

    Raises ``StateError`` when local evidence changes during an outside read.
    Resources are the rows with a tool label or a local record; ``show_all`` only
    expands the other rows.
    ``charges`` alone enables ledger reads, once per eligible recorded resource.
    Recovery, provenance, retention and resolutions come from the same frame.
    """
    found = collect_inventory(root, scopes, probe_lock=probe_lock)
    evidence = found.evidence
    records = records_by_key(found)
    grouped = [
        (p, tuple(provider_rows(p, tool.label_prefix, records)))
        for p in found.providers
    ]
    kept = tuple(r for _, rows in grouped for r in rows if r.owned or r.recorded)
    rows = with_terms(root, evidence.observed, kept)
    if connections is not None:
        proofs = proofs_of(found.providers)
        rows = tuple(linked(r, root, connections, proofs, tool) for r in rows)
    rows = with_history(rows, evidence)
    missing = missing_scopes(found)
    rows, coverage = billed(found, missing, rows, scopes, charges)
    if any(row.resource is not None for row in rows):
        evidence.require_current(observe(root, probe_lock=probe_lock))
    others = (foreign_rows(p, r, show_all=show_all) for p, r in grouped)
    found_issues = (
        *resource_issues(found, tool.label_prefix),
        *operation_issues(evidence),
    )
    return RecoveryReport(
        root,
        rows,
        tuple(item for item in others if item is not None),
        active_operations(evidence),
        (
            *returned_issues(root, found, found_issues, tool),
            *contradiction_issues(evidence.inventory.facts.contradictions, tool),
        ),
        provider_errors(found, missing),
        coverage,
        None if charges is None else charges.window,
        found.unsighted(),
        recovery_notice(evidence, tool),
        resolution_rows(evidence),
    )
