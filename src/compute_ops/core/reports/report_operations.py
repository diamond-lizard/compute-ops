#!/usr/bin/env python3
# Project active operations into neutral rows with their known targets.
"""Only a held operation lock makes work active; nothing is guessed or probed here."""

from typing import TYPE_CHECKING

from compute_ops.core.reports.report_operation_types import (
    OperationRow,
    OperationTarget,
)
from compute_ops.core.state.operation_probe import Liveness
from compute_ops.core.state.unproven_ids import unproven_id
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from collections.abc import Iterator

    from compute_ops.core.state.operation_observations import Work
    from compute_ops.core.state.snapshots import ReportEvidence


def _known(work: Work) -> Iterator[OperationTarget]:
    """Yield each target whose ID and kind the durable record establishes."""
    provider = work.outcome.provider
    for attempt in work.attempts:
        native = attempt.result_id or unproven_id(attempt)
        if native is not None:
            yield OperationTarget(
                attempt.quote.kind, ResourceId(attempt.provider, native)
            )
    for request in work.deletions:
        yield OperationTarget(request.kind, request.identity)
    if work.existing_volume is not None:
        volume = ResourceId(provider, work.existing_volume)
        yield OperationTarget(ResourceKind.VOLUME, volume)
    if work.startup is not None:
        yield OperationTarget(ResourceKind.INSTANCE, work.startup.instance)
        if work.startup.volume is not None:
            yield OperationTarget(ResourceKind.VOLUME, work.startup.volume)


def active_operations(evidence: ReportEvidence) -> tuple[OperationRow, ...]:
    """Describe work whose lock is held now, at the stage last recorded."""
    rows = []
    for item in evidence.operations:
        if item.liveness is not Liveness.ACTIVE:
            continue
        work, outcome = item.work, item.work.outcome
        targets = tuple(dict.fromkeys(_known(work)))
        attempts = tuple(attempt.attempt_id for attempt in work.attempts)
        rows.append(
            OperationRow(
                outcome.op_id,
                outcome.provider,
                outcome.purpose,
                outcome.stage,
                attempts,
                targets,
            )
        )
    return tuple(rows)
