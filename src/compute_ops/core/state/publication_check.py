#!/usr/bin/env python3
# Verify the independently opened private or installed database against its seal.
"""Never grant writable access through an interrupted publication receipt."""

from contextlib import ExitStack
from typing import TYPE_CHECKING

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation_access import access_tree
from compute_ops.core.state.publication_files import (
    pin_inventory,
    require_no_executions,
)
from compute_ops.core.state.publication_records import observed
from compute_ops.core.state.publication_tree import Tree, pin
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import Stamp, stamp

if TYPE_CHECKING:
    from compute_ops.core.state.publication_io import Publication
    from compute_ops.core.state.publication_receipt import Switch
    from compute_ops.core.state.publication_seal import Evidence


def _read(tree: Tree, plan: Switch) -> Evidence:
    expected = plan.incoming
    tree.require_marker(expected)
    tree.files()
    require_no_executions(tree)
    pins = pin_inventory(tree)
    with (
        access_tree(tree.job.guard, (tree.path, tree.fd, expected)) as grant,
        tree.job.incoming_snapshot(grant) as db,
    ):
        if plan.prior is not None and pending_recovery(db) is None:
            message = "A replacement installation must require recovery"
            raise StateError(message)
        return observed(db, pins)


def verify_incoming(tree: Tree, plan: Switch) -> Stamp:
    """Compare every record and pin to the pre-switch commitment."""
    facts = _read(tree, plan)
    if facts.stamp.revision != 1 or facts.seal(plan) != plan.seal:
        message = f"Publication seal mismatch at {tree.path}; keep both trees"
        raise StateError(message)
    return facts.stamp


def verify_outgoing(job: Publication, expected: Stamp) -> None:
    """Reject a stale destination even if the installation ID still matches."""
    with ExitStack() as stack:
        tree = pin(stack, job, "active")
        tree.require_marker(expected.installation_id)
        pinned = (tree.path, tree.fd, expected.installation_id)
        access = access_tree(job.guard, pinned)
        with access as live, snapshot(live) as db:
            _expect(stamp(db), expected)


def _expect(current: Stamp, expected: Stamp) -> None:
    if current != expected:
        message = "Destination changed after approval; repeat preflight"
        raise StateError(message)


def check_visible(job: Publication, plan: Switch) -> Stamp:
    """Verify B at the active name before discarding any predecessor."""
    with ExitStack() as stack:
        active = pin(stack, job, "active")
        return verify_incoming(active, plan)
