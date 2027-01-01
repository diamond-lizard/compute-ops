#!/usr/bin/env python3
# Name the safe next steps for a replacement that is blocked; no I/O.
"""Restoring never releases uncertainty; each step points to its source."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.recovery.preflight_step_types import Step, StepKind
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.recovery.preflight_compare_types import LostCreate
    from compute_ops.core.recovery.preflight_comparison import Comparison
    from compute_ops.core.recovery.preflight_unreadable_types import UnreadableCreate


def _unresolved_kind(kind: ResourceKind | None) -> StepKind:
    """Return the step for an unresolved creation of a kind, None if unreadable.

    A creation of either kind can be released; an unknown one is only checked.
    """
    if kind is None:
        return StepKind.CHECK_UNKNOWN_CREATION
    return StepKind.SETTLE_ATTEMPT


def _console_check(kind: ResourceKind | None) -> StepKind:
    """Return the console check for a creation whose own record cannot be read."""
    if kind is ResourceKind.VOLUME:
        return StepKind.CHECK_VOLUME_CREATION
    return StepKind.CHECK_INSTANCE_CREATION


def _create_step(lost: LostCreate) -> Step:
    """Handle an unresolved attempt by kind; a confirmed one here was never seen."""
    attempt = lost.old.attempt
    if attempt.status is not AttemptStatus.CONFIRMED:
        kind = _unresolved_kind(attempt.quote.kind)
        return Step(kind=kind, argument=attempt.attempt_id)
    target = f"{attempt.provider}:{attempt.result_id}"
    if lost.old.misfit:
        return Step(kind=StepKind.CHECK_DAMAGED_INSTANCE, argument=target)
    kind = StepKind.RESOLVE_FORGOTTEN if lost.forgotten else StepKind.RESOLVE_INSTANCE
    return Step(kind=kind, argument=target)


def _unreadable_step(item: UnreadableCreate) -> Step | None:
    """Like a readable create; an unseen instance needs a readable ID.

    A creation or instance whose own record cannot be read is only checked in the
    console, because no command can release, destroy or forget it. So is an
    unreadable volume creation, except where only a saved price is damaged: that
    one is checked and then released.
    """
    if item.status is not AttemptStatus.CONFIRMED:
        if item.price_only:
            kind = StepKind.SETTLE_UNPRICED_VOLUME
            return Step(kind=kind, argument=item.attempt_id)
        kind = _unresolved_kind(item.kind)
        volume = item.kind is ResourceKind.VOLUME
        if kind is StepKind.SETTLE_ATTEMPT and (volume or not item.usable):
            kind = _console_check(item.kind)
        return Step(kind=kind, argument=item.attempt_id)
    if item.provider is None or item.result_id is None:
        return None
    kind = StepKind.CHECK_UNREADABLE_INSTANCE
    if item.usable:
        kind = StepKind.RESOLVE_INSTANCE
    return Step(kind=kind, argument=f"{item.provider}:{item.result_id}")


def next_steps(found: Comparison) -> tuple[Step, ...]:
    """Name each exact attempt, instance or volume, then a preserving snapshot.

    Every backup is refused while an attempt of the current state is unreadable,
    since none can be matched with it, or while a lost delete has no known
    account, since none can repeat it. No snapshot is suggested then.
    """
    steps = [_create_step(c) for c in found.lost_creates]
    unreadable = map(_unreadable_step, found.lost_unreadable)
    steps += [step for step in unreadable if step is not None]
    steps += [
        Step(kind=StepKind.RESOLVE_VOLUME, argument=qualified(d.old.identity))
        for d in found.lost_deletes
    ]
    unmatchable = found.lost_unreadable or any(
        d.old.account is None for d in found.lost_deletes
    )
    if found.blocked and not unmatchable:
        steps.append(Step(kind=StepKind.PRESERVING_SNAPSHOT, argument=None))
    return tuple(steps)
