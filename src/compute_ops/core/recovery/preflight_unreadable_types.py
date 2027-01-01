#!/usr/bin/env python3
# Describe a known creation that could not be read; imported, never run.
"""Only what was still readable is kept; nothing is inferred."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from compute_ops.core.recovery.preflight_gap_types import GapReason
    from compute_ops.core.recovery.preflight_step_types import StepKind
    from compute_ops.core.state.attempts import AttemptStatus
    from compute_ops.providers.base.identity import ResourceKind


@dataclass(frozen=True, slots=True, kw_only=True)
class UnreadableCreate:
    """A known unresolved or unseen attempt whose terms or link could not be read.

    Other fields are None if even the attempt row failed; it never matches by ID.
    usable is True only if the attempt and its account binding were read, so
    that only its volume link failed. unpriced is the step for an attempt whose
    records were read apart from a damaged saved price, if a command fits it.
    """

    attempt_id: str
    provider: str | None
    kind: ResourceKind | None
    label: str | None
    status: AttemptStatus | None
    reason: GapReason
    usable: bool
    result_id: str | None = None
    unpriced: StepKind | None = None

    @property
    def price_only(self) -> bool:
        """Say whether a command is named although a saved price is damaged."""
        return self.unpriced is not None
