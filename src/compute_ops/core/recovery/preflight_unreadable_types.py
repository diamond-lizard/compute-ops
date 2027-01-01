#!/usr/bin/env python3
# Describe a known creation that could not be read; imported, never run.
"""Only what was still readable is kept; nothing is inferred."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from compute_ops.core.recovery.preflight_gap_types import GapReason
    from compute_ops.core.state.attempts import AttemptStatus
    from compute_ops.providers.base.identity import ResourceKind


@dataclass(frozen=True, slots=True, kw_only=True)
class UnreadableCreate:
    """A known unresolved or unseen attempt whose terms or link could not be read.

    Other fields are None if even the attempt row failed; it never matches by ID.
    usable is True only if the attempt and its account binding were read, so
    that only its volume link failed. price_only is True only for a volume
    attempt whose records were read apart from a damaged saved price.
    """

    attempt_id: str
    provider: str | None
    kind: ResourceKind | None
    label: str | None
    status: AttemptStatus | None
    reason: GapReason
    usable: bool
    result_id: str | None = None
    price_only: bool = False
