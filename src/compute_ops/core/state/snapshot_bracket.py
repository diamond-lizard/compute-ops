#!/usr/bin/env python3
# Return an inventory only when local evidence is unchanged around it.
"""Callers decide whether to refresh or stop after a changed installation."""

from typing import TYPE_CHECKING

from compute_ops.core.state.operation_probe import LockProbe, probe
from compute_ops.core.state.snapshots import ReportEvidence, observe

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


def bracket[T](
    root: Path,
    inventory: Callable[[ReportEvidence], T],
    *,
    slots: tuple[int, ...] = (),
    probe_lock: LockProbe = probe,
) -> tuple[ReportEvidence, T]:
    """Return only consistent results; callers decide whether to refresh or stop."""
    before = observe(root, slots, probe_lock=probe_lock)
    before.require_inspected()
    result = inventory(before)
    before.require_current(observe(root, slots, probe_lock=probe_lock))
    return before, result
