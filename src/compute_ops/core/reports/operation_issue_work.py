#!/usr/bin/env python3
# Build the issues that unfinished inactive work explains as a whole.
"""Readiness needs the exact recorded instance, absent or settled removal aside."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.reports.issues import Issue, IssueType
from compute_ops.core.state.deletion_types import DeleteOutcome
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from collections.abc import Sequence

    from compute_ops.core.state.operation_observations import Work
    from compute_ops.core.state.readiness import Readiness
    from compute_ops.core.state.resources import Resource

_REMOVED = (DeleteOutcome.DELETED, DeleteOutcome.GONE, DeleteOutcome.FORGOTTEN)


def _missing(facts: Readiness) -> str:
    """Name the absent evidence, leaving the volume mount as the remainder."""
    gaps = [
        name
        for name, seen in (("SSH", facts.ssh_at), ("host-key pin", facts.pin_at))
        if seen is None
    ]
    return ", ".join(gaps or ["volume mount"])


def _present(facts: Readiness, work: Work, records: Sequence[Resource]) -> bool:
    """Match the recorded instance of this attempt, unless its removal settled."""
    removed = any(
        d.identity == facts.instance and d.kind is ResourceKind.INSTANCE
        for d in work.deletions
        if d.outcome in _REMOVED
    )
    return not removed and any(
        r.target.identity == facts.instance
        and r.target.kind is ResourceKind.INSTANCE
        and r.attempt_id == facts.attempt_id
        for r in records
    )


def incomplete(work: Work, records: Sequence[Resource]) -> list[Issue]:
    """Report a confirmed instance that lacks required startup evidence."""
    facts = work.startup
    if facts is None or facts.ready or not _present(facts, work, records):
        return []
    outcome = work.outcome
    return [
        Issue(
            IssueType.INCOMPLETE_READINESS,
            provider=facts.instance.provider,
            kind=ResourceKind.INSTANCE,
            ref=facts.instance,
            attempt_id=facts.attempt_id,
            operation_id=outcome.op_id,
            stage=outcome.stage,
            action=(
                f"Startup of {qualified(facts.instance)} lacks {_missing(facts)} "
                "evidence; finish or clean up the rental"
            ),
        )
    ]
