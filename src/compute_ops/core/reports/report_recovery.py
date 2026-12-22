#!/usr/bin/env python3
# Project recovery facts from one consistent frame into the neutral report model.
"""Only durable evidence in the frame labels anything; nothing is inferred."""

from typing import TYPE_CHECKING

from compute_ops.core.reports.report_recovery_types import (
    RecoveryNotice,
    ResolutionRow,
    ResourceHistory,
)
from compute_ops.core.reports.report_rows import promoted
from compute_ops.core.reports.resource_keys import key_of
from compute_ops.core.state.resources import Provenance
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from compute_ops.core.reports.report_types import ReportRow
    from compute_ops.core.reports.resource_keys import Key
    from compute_ops.core.state.retention_view import Retained
    from compute_ops.core.state.snapshots import ReportEvidence
    from compute_ops.core.tool_identity import ToolIdentity


def recovery_notice(
    evidence: ReportEvidence, tool: ToolIdentity
) -> RecoveryNotice | None:
    """Describe the active recovery; only its assessment may lift the gate."""
    found = evidence.recovery
    if found is None:
        return None
    resume = (tool.command_name, "restore-state", "--resume")
    gap = found.inspection_gap is not None
    return RecoveryNotice(found.snapshot_id, found.installed_at, gap, resume)


def resolution_rows(evidence: ReportEvidence) -> tuple[ResolutionRow, ...]:
    """List the recorded recovery actions of this installation, oldest first."""
    return tuple(
        ResolutionRow(
            r.action.value,
            r.provider,
            r.kind,
            None if r.native_id is None else ResourceId(r.provider, r.native_id),
            r.attempt_id,
            r.op_id,
            r.at,
        )
        for r in evidence.inventory.facts.resolutions
    )


def _history(row: ReportRow, held: Mapping[Key, Retained]) -> ResourceHistory | None:
    """Show manual provenance, and retention only where a retained record exists."""
    resource = row.resource
    if resource is None:
        return None
    kept = held.get(key_of(resource.target.identity, resource.target.kind))
    if kept is None and resource.provenance is not Provenance.MANUAL:
        return None
    return ResourceHistory(
        resource.provenance,
        kept is not None,
        kept is not None and kept.restored,
        None if kept is None else kept.retained_at,
        resource.attempt_id,
        () if kept is None else kept.gaps,
    )


def with_history(
    rows: Sequence[ReportRow], evidence: ReportEvidence
) -> tuple[ReportRow, ...]:
    """Attach provenance and retention to recorded rows from the same frame."""
    held = {key_of(k.ref, k.kind): k for k in evidence.inventory.facts.retained}
    return tuple(promoted(r, history=_history(r, held)) for r in rows)
