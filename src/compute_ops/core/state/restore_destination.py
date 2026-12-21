#!/usr/bin/env python3
# Capture the outgoing destination of a restore under the caller's guard.
"""Read-only: layout and file metadata only, never the live database."""

from contextlib import ExitStack
from typing import TYPE_CHECKING

from compute_ops.core.state.layout import Status, pin_layout
from compute_ops.core.state.managed_paths import directory_identity
from compute_ops.core.state.publication_context import Destination
from compute_ops.core.state.publication_receipt import Stable, Switch
from compute_ops.core.state.restore_witness import Uninspected, observe
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    import os

    from compute_ops.core.state.installation_guard import Guard
    from compute_ops.core.state.transactions import Stamp

__all__ = ["capture_destination", "describe_uninspected"]


def _accept(info: os.stat_result) -> None:
    """Observation excludes nothing; protected inputs are checked separately."""


def _seen(guard: Guard, active: str, pinned: int) -> Uninspected:
    contents = observe(guard.root / "active", pinned, _accept)
    return Uninspected(active, directory_identity(pinned), contents)


def describe_uninspected(guard: Guard) -> Uninspected:
    """Describe a managed active tree for the prompt; this grants nothing."""
    with ExitStack() as stack:
        layout, pinned = pin_layout(stack, guard)
        if (
            layout.status is not Status.MANAGED
            or layout.active is None
            or pinned is None
        ):
            message = f"No managed active installation to describe at {guard.root}"
            raise StateError(message)
        return _seen(guard, layout.active, pinned)


def _choose(
    previous: Stable | None,
    seen: Uninspected,
    stamp: Stamp | None,
    acknowledged: Uninspected | None,
) -> Destination:
    if stamp is not None:
        if acknowledged is not None or stamp.installation_id != seen.installation_id:
            message = "Active installation differs from the inspected one; repeat"
            raise StateError(message)
        return Destination(previous, stamp, seen.inode)
    if acknowledged != seen:
        message = (
            "Uninspected active installation needs acknowledgement of exactly "
            "what was observed; repeat inspection"
        )
        raise StateError(message)
    return Destination(previous, None, seen.inode, uninspected=seen)


def _vacant(
    previous: Stable | None, stamp: Stamp | None, acknowledged: Uninspected | None
) -> Destination:
    if stamp is not None or acknowledged is not None:
        message = "No active installation matches the supplied inspection"
        raise StateError(message)
    return Destination(previous, None, None)


def capture_destination(
    guard: Guard,
    stamp: Stamp | None,
    *,
    acknowledged: Uninspected | None = None,
) -> Destination:
    """Describe the outgoing mapping without opening any database.

    ``stamp`` comes from the caller's guarded inspection of a readable tree.
    Without one, a managed tree is described only if ``acknowledged`` equals a
    fresh observation exactly. An absent or lost destination keeps its prior
    receipt; an interrupted publication is refused.
    """
    with ExitStack() as stack:
        layout, pinned = pin_layout(stack, guard)
        previous = layout.receipt
        if layout.status is Status.INTERRUPTED or isinstance(previous, Switch):
            message = f"Interrupted publication at {guard.root}; inspect first"
            raise StateError(message)
        if layout.active is None or pinned is None:
            return _vacant(previous, stamp, acknowledged)
        seen = _seen(guard, layout.active, pinned)
        return _choose(previous, seen, stamp, acknowledged)
