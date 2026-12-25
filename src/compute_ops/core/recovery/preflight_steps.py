#!/usr/bin/env python3
# Name the safe next steps for a replacement that is blocked; no I/O.
"""Restoring never releases uncertainty; each step points to its source."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.recovery.preflight_compare_types import LostCreate
    from compute_ops.core.recovery.preflight_comparison import Comparison
    from compute_ops.core.recovery.preflight_types import UnreadableCreate


class StepKind(StrEnum):
    """Resolutions, or checks where none exists; restoring releases nothing."""

    SETTLE_ATTEMPT = "settle_attempt"
    CHECK_VOLUME_CREATION = "check_volume_creation"
    CHECK_UNKNOWN_CREATION = "check_unknown_creation"
    RESOLVE_INSTANCE = "resolve_instance"
    RESOLVE_FORGOTTEN = "resolve_forgotten"
    RESOLVE_VOLUME = "resolve_volume"
    PRESERVING_SNAPSHOT = "preserving_snapshot"


@dataclass(frozen=True, slots=True, kw_only=True)
class Step:
    """One recovery step: local attempt ID, or qualified instance or volume."""

    kind: StepKind
    argument: str | None


def _unresolved_kind(kind: ResourceKind | None) -> StepKind:
    """Return the step for an unresolved creation of a kind, None if unreadable.

    Only an instance creation can be released; an unknown one could be a volume.
    """
    if kind is None:
        return StepKind.CHECK_UNKNOWN_CREATION
    if kind is ResourceKind.INSTANCE:
        return StepKind.SETTLE_ATTEMPT
    return StepKind.CHECK_VOLUME_CREATION


def _create_step(lost: LostCreate) -> Step:
    """Handle an unresolved attempt by kind; a confirmed one here was never seen."""
    attempt = lost.old.attempt
    if attempt.status is not AttemptStatus.CONFIRMED:
        kind = _unresolved_kind(attempt.quote.kind)
        return Step(kind=kind, argument=attempt.attempt_id)
    target = f"{attempt.provider}:{attempt.result_id}"
    kind = StepKind.RESOLVE_FORGOTTEN if lost.forgotten else StepKind.RESOLVE_INSTANCE
    return Step(kind=kind, argument=target)


def _unreadable_step(item: UnreadableCreate) -> Step | None:
    """Like a readable create; an unseen instance needs a readable ID."""
    if item.status is not AttemptStatus.CONFIRMED:
        return Step(kind=_unresolved_kind(item.kind), argument=item.attempt_id)
    if item.provider is None or item.result_id is None:
        return None
    target = f"{item.provider}:{item.result_id}"
    return Step(kind=StepKind.RESOLVE_INSTANCE, argument=target)


def next_steps(found: Comparison) -> tuple[Step, ...]:
    """Name each exact attempt, instance or volume, then a preserving snapshot.

    No snapshot satisfies an unreadable attempt of the current state, so none is
    suggested while that is all that blocks.
    """
    steps = [_create_step(c) for c in found.lost_creates]
    unreadable = map(_unreadable_step, found.lost_unreadable)
    steps += [step for step in unreadable if step is not None]
    steps += [
        Step(kind=StepKind.RESOLVE_VOLUME, argument=qualified(d.old.identity))
        for d in found.lost_deletes
    ]
    if (
        found.lost_creates
        or found.lost_deletes
        or found.incoming_gaps
        or found.incoming_unreadable
    ):
        steps.append(Step(kind=StepKind.PRESERVING_SNAPSHOT, argument=None))
    return tuple(steps)
