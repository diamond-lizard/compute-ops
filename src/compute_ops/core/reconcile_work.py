#!/usr/bin/env python3
# Derive what is running, stalled, unsettled or left behind from one guarded capture.
"""Only exact, currently executing work explains a gap; nothing else is excused."""

from typing import TYPE_CHECKING

from compute_ops.core.reconcile_work_types import OperationView
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.operation_probe import Liveness

if TYPE_CHECKING:
    from collections.abc import Sequence

    from compute_ops.core.reconcile_types import ResourceView
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.state.operation_observations import ObservedOperation

SETTLED = frozenset({AttemptStatus.CONFIRMED, AttemptStatus.RELEASED})


def unsettled(operations: Sequence[ObservedOperation]) -> tuple[Attempt, ...]:
    """Return attempts this project cannot vouch for, outside running work."""
    return tuple(
        attempt
        for item in operations
        if item.liveness is not Liveness.ACTIVE
        for attempt in item.work.attempts
        if attempt.status not in SETTLED
    )


def _view(item: ObservedOperation) -> OperationView:
    """Return one operation with its attempts and the targets they name."""
    work = item.work
    named = (a.result_id or a.candidate_id for a in work.attempts)
    return OperationView(
        work.outcome.op_id,
        work.outcome.stage,
        work.outcome.provider,
        tuple(a.attempt_id for a in work.attempts),
        tuple(f"{work.outcome.provider}:{native}" for native in named if native),
    )


def active_work(operations: Sequence[ObservedOperation]) -> tuple[OperationView, ...]:
    """Return operations a live lock holder is executing right now."""
    return tuple(_view(i) for i in operations if i.liveness is Liveness.ACTIVE)


def interrupted_work(
    operations: Sequence[ObservedOperation],
) -> tuple[OperationView, ...]:
    """Return unfinished, holderless work no unsettled attempt already covers."""
    return tuple(
        _view(i)
        for i in operations
        if i.liveness is Liveness.INACTIVE and not unsettled((i,))
    )


def creating(operations: Sequence[ObservedOperation], view: ResourceView) -> bool:
    """Return whether running work is creating exactly this live resource."""
    return any(i.creating(view.ref, view.kind, view.label) for i in operations)


def deleting(operations: Sequence[ObservedOperation], view: ResourceView) -> bool:
    """Return whether running work is deleting exactly this recorded resource."""
    return any(i.deleting(view.ref, view.kind) for i in operations)
