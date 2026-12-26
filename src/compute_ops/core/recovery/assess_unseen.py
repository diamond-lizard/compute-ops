#!/usr/bin/env python3
# Block recovery on every created instance which no provider read has shown.
"""A listing alone lifts nothing; a sighting or a settled instance ends the block."""

from typing import TYPE_CHECKING

from compute_ops.core.recovery.assess_types import Code, Finding
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from collections.abc import Iterator

    from compute_ops.core.state.snapshots import ReportEvidence

_DETAIL = "never seen since it was created; it may still be billing"


def unseen_findings(evidence: ReportEvidence) -> Iterator[Finding]:
    """Name each pending unseen instance by ID, label and attempt."""
    for item in evidence.inventory.facts.unseen_instances:
        yield Finding(
            code=Code.UNSEEN_INSTANCE,
            provider=item.instance.provider,
            kind=ResourceKind.INSTANCE,
            ref=item.instance,
            attempt_id=item.attempt_id,
            label=item.label,
            detail=_DETAIL,
        )
