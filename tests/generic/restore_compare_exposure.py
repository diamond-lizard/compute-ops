#!/usr/bin/env python3
# Build whole exposures, deletes, gaps and unreadable attempts for comparison tests.
"""Omitted facets are explicitly empty, never unreadable; gaps are always explicit."""

from pathlib import Path
from typing import TYPE_CHECKING

from restore_compare_support import BOUND_ACCOUNTS, OLD, PROVIDER, attempt_id

from compute_ops.core.recovery.preflight_gap_types import (
    GapReason,
    GapSection,
    InspectionGap,
)
from compute_ops.core.recovery.preflight_types import (
    CreateExposure,
    DeleteExposure,
    Exposure,
)
from compute_ops.core.recovery.preflight_unreadable_types import UnreadableCreate
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from compute_ops.core.state.attempts import AttemptStatus
    from compute_ops.providers.base.identity import ResourceKind


def delete(n: int, account: str | None = OLD, ordinal: int = 1) -> DeleteExposure:
    """Build one outstanding volume-delete exclusion."""
    return DeleteExposure(
        account=account,
        identity=ResourceId(PROVIDER, f"vol-{n}"),
        delete_id=f"d{n}-{ordinal}",
        ordinal=ordinal,
    )


def unreadable(
    n: int,
    kind: ResourceKind | None = None,
    status: AttemptStatus | None = None,
    *,
    usable: bool = False,
) -> UnreadableCreate:
    """Build a known unresolved attempt whose terms could not be read."""
    return UnreadableCreate(
        attempt_id=attempt_id(n),
        provider=PROVIDER,
        kind=kind,
        label=None,
        status=status,
        reason=GapReason.UNREADABLE,
        usable=usable,
    )


def gap(
    subject: str | None = None,
    section: GapSection = GapSection.DATABASE,
    reason: GapReason = GapReason.UNREADABLE,
) -> InspectionGap:
    """Build one disclosed inspection gap."""
    return InspectionGap(
        path=Path("active/state.db"),
        section=section,
        reason=reason,
        subject=subject,
    )


def exposure(
    *,
    creates: tuple[CreateExposure, ...] = (),
    deletes: tuple[DeleteExposure, ...] = (),
    gaps: tuple[InspectionGap, ...] = (),
    accounts: tuple[tuple[str, str], ...] = BOUND_ACCOUNTS,
    unreadable_creates: tuple[UnreadableCreate, ...] = (),
) -> Exposure:
    """Build an exposure with no resources, charges, recovery or stamp."""
    return Exposure(
        bindings=accounts,
        creates=creates,
        unreadable_creates=unreadable_creates,
        volume_deletes=deletes,
        resources=(),
        charges=(),
        recovery=None,
        gaps=gaps,
        stamp=None,
    )
