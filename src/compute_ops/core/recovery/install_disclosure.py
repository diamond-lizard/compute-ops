#!/usr/bin/env python3
# Carry everything a restoration decision is shown; imported, never run.
"""The preview adds the decision-specific facts to the shared scope findings."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from compute_ops.core.recovery.preflight_compare_types import AccountTransition
    from compute_ops.core.recovery.preflight_gap_types import InspectionGap
    from compute_ops.core.recovery.preflight_preview import Preview
    from compute_ops.core.state.recovery import Recovery
    from compute_ops.core.state.recovery_progress import Action
    from compute_ops.providers.base.identity import ResourceKind


@dataclass(frozen=True, slots=True, kw_only=True)
class Intervention:
    """One local resolution recorded since the outgoing recovery began.

    Identifiers are evidence only; a replacement would lose the record.
    """

    revision: int
    action: Action
    provider: str
    kind: ResourceKind
    native_id: str | None
    attempt_id: str | None
    op_id: str | None
    at: int


@dataclass(frozen=True, slots=True, kw_only=True)
class InstallPreview:
    """The scope and each separate question a restoration can raise.

    ``uncertainty`` lists the outgoing parts that could not be read, and the
    answer to it never waives a known blocker. ``progress`` is the recovery
    that replacement would end and ``interventions`` the resolutions it would
    lose. Nothing here holds a credential or a provider response.
    """

    base: Preview
    source_identity: tuple[int, int]
    uncertainty: tuple[InspectionGap, ...]
    transitions: tuple[AccountTransition, ...]
    progress: Recovery | None
    interventions: tuple[Intervention, ...]
