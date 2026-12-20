#!/usr/bin/env python3
# Settle one consistent frame, probing outside SQL and retrying a bounded once.
"""Report local evidence only from frames that stopped changing during probes."""

from typing import TYPE_CHECKING

from compute_ops.core.state.report_evidence import capture
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.state.installation import Installation
    from compute_ops.core.state.operation_observations import ObservedOperation
    from compute_ops.core.state.operation_probe import LockProbe
    from compute_ops.core.state.report_evidence import Frame


def recheck(tree: Installation, slots: tuple[int, ...], frame: Frame) -> None:
    """Bound retries even if a writer keeps committing between probes."""
    if capture(tree, slots, frame) != frame:
        message = "Local state kept changing; refresh incomplete observations"
        raise StateError(message)


def settled(
    tree: Installation,
    slots: tuple[int, ...],
    probe_lock: LockProbe,
) -> tuple[Frame, tuple[ObservedOperation, ...]]:
    """Probe once and, after concurrent change, once more with fresh facts."""
    frame = capture(tree, slots, None)
    items = frame.inspect(tree, probe_lock)
    latest = capture(tree, slots, frame)
    if latest != frame:
        items = latest.inspect(tree, probe_lock)
        recheck(tree, slots, latest)
    return latest, items
