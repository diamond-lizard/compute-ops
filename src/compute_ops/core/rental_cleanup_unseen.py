#!/usr/bin/env python3
# Imported by the cleanup report: an unseen instance stays pending after any send.
"""Neither spent tries nor an acknowledgement says anything about it."""

from typing import TYPE_CHECKING

from compute_ops.core.deletion_port import Target
from compute_ops.core.destroy_gone import UnseenPendingError
from compute_ops.core.destroy_resume_results import Result, Status, what
from compute_ops.core.state.unseen_instances import unseen_instance
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Mapping

    from compute_ops.core.state.cleanup_state import Cleanup


def unseen_results(
    db: sqlite3.Connection,
    work: Cleanup,
    outcomes: Mapping[ResourceKind, tuple[str, str | None]],
) -> dict[ResourceKind, Result]:
    """Restate the outcome of a delete sent for a still unseen instance.

    An explicit destroy's acknowledged delete counts as sent too.
    """
    machine, kind = work.instance, ResourceKind.INSTANCE
    if machine is None or machine.identity is None:
        return {}
    if kind not in outcomes and not machine.acknowledged:
        return {}
    hidden = unseen_instance(db, machine.identity, kind)
    if hidden is None:
        return {}
    target = Target(machine.identity, kind)
    why = UnseenPendingError(hidden, acknowledged=machine.acknowledged)
    return {kind: Result(target, Status.UNSEEN, f"{what(target)}: {why}")}
