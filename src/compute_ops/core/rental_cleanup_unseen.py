#!/usr/bin/env python3
# Imported by the cleanup report: an unseen instance stays pending and is named.
"""Spent tries say nothing about it, nor does an acknowledgement alone."""

from dataclasses import replace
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
    stopped: Mapping[ResourceKind, Result],
) -> dict[ResourceKind, Result]:
    """Restate what cleanup says about a still unseen instance.

    A stopped turn keeps its reason and also names the instance. Otherwise a sent
    delete is restated; an explicit destroy's acknowledged one counts as sent too.
    """
    machine, kind = work.instance, ResourceKind.INSTANCE
    if machine is None or machine.identity is None:
        return {}
    halted = stopped.get(kind)
    if halted is None and kind not in outcomes and not machine.acknowledged:
        return {}
    hidden = unseen_instance(db, machine.identity, kind)
    if hidden is None:
        return {}
    if halted is not None:
        named = (
            f"{halted.detail}; the provider has never shown {hidden}, so it may "
            "exist and be billing"
        )
        return {kind: replace(halted, detail=named)}
    target = Target(machine.identity, kind)
    why = UnseenPendingError(hidden, acknowledged=machine.acknowledged)
    return {kind: Result(target, Status.UNSEEN, f"{what(target)}: {why}")}
