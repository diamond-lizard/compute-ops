#!/usr/bin/env python3
# Define the recovery additions to a report without changing the plain model.
"""Plain values only; a normal report stays a plain Report with plain rows."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.reports.report_types import Report, ReportRow

if TYPE_CHECKING:
    from compute_ops.core.reports.report_saved_pin import SavedEndpoint
    from compute_ops.core.state.resources import Provenance
    from compute_ops.providers.base.identity import ResourceId, ResourceKind


@dataclass(frozen=True, slots=True)
class RecoveryNotice:
    """An active restoration recovery: its snapshot, time and the one way out.

    ``resume`` is the argument vector of the only action that may lift the gate.
    """

    snapshot_id: str
    installed_at: int
    inspection_gap: bool
    resume: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ResolutionRow:
    """One audited recovery action, exactly as recorded."""

    action: str
    provider: str
    kind: ResourceKind
    ref: ResourceId | None
    attempt_id: str | None
    operation_id: str | None
    at: int


@dataclass(frozen=True, slots=True)
class ResourceHistory:
    """Provenance and explicit retention of one recorded resource.

    Retention never makes the resource ready: ``gaps`` names the historical
    evidence that is still absent, and the original terms are untouched.
    """

    provenance: Provenance
    retained: bool
    restored: bool
    retained_at: int | None
    attempt_id: str | None
    gaps: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RecoveryRow(ReportRow):
    """A row that also carries a saved restored endpoint and/or its history."""

    saved: SavedEndpoint | None = None
    history: ResourceHistory | None = None


@dataclass(frozen=True, slots=True)
class RecoveryReport(Report):
    """A report plus the recovery notice and the recorded resolutions."""

    recovery: RecoveryNotice | None = None
    resolutions: tuple[ResolutionRow, ...] = ()
