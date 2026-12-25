#!/usr/bin/env python3
# Carry a comparison's findings in separate fields; imported, never run.
"""Blockers are unconditional; each other flag asks for its own answer."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from compute_ops.core.recovery.preflight_compare_types import (
        AccountTransition,
        LostCreate,
        LostDelete,
    )
    from compute_ops.core.recovery.preflight_gap_types import InspectionGap
    from compute_ops.core.recovery.preflight_types import DeleteExposure
    from compute_ops.core.recovery.preflight_unreadable_types import UnreadableCreate
    from compute_ops.core.state.recovery import Recovery


@dataclass(frozen=True, slots=True, kw_only=True)
class Comparison:
    """What replacement would lose, each kind in its own field.

    No acknowledgement waives a blocker; the other flags never unblock each other.
    """

    lost_creates: tuple[LostCreate, ...]
    lost_unreadable: tuple[UnreadableCreate, ...]
    lost_deletes: tuple[LostDelete, ...]
    incoming_gaps: tuple[InspectionGap, ...]
    incoming_unreadable: tuple[UnreadableCreate, ...]
    transitions: tuple[AccountTransition, ...]
    excluded_deletes: tuple[DeleteExposure, ...]
    outgoing_gaps: tuple[InspectionGap, ...]
    pending: Recovery | None

    @property
    def blocked(self) -> bool:
        """Report known blockers: lost evidence or an unreadable snapshot."""
        return bool(
            self.lost_creates
            or self.lost_unreadable
            or self.lost_deletes
            or self.incoming_gaps
            or self.incoming_unreadable
        )

    @property
    def needs_inspection_ack(self) -> bool:
        """Report unknown outgoing exposure needing its own acknowledgement."""
        return bool(self.outgoing_gaps)

    @property
    def needs_account_consent(self) -> bool:
        """Report known account changes that need separate consent."""
        return bool(self.transitions)

    @property
    def needs_progress_ack(self) -> bool:
        """Report incomplete recovery whose progress would be discarded."""
        return self.pending is not None
