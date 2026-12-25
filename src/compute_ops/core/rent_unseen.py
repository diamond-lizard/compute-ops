#!/usr/bin/env python3
# Imported by rent preparation and admission: unseen instances stop every rental.
"""A rental first looks for each unseen instance, and rents only with none left."""

from typing import TYPE_CHECKING

from compute_ops.core.deletion_port import Target
from compute_ops.core.exit_text import unseen_exits
from compute_ops.core.state.bindings import account_id
from compute_ops.core.state.database import change, snapshot
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.installation import installation
from compute_ops.core.state.sightings import record_sighting
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.core.state.unseen_instances import unseen_instances
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

    from compute_ops.core.destroy_resume_results import Resolved, Resolver
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.unseen_instances import UnseenInstance
    from compute_ops.core.state_access import StateAccess
    from compute_ops.core.tool_identity import ToolIdentity


def pending_unseen(root: Path) -> tuple[UnseenInstance, ...]:
    """Read every pending unseen instance from the current state."""
    with installation(root) as tree, snapshot(tree) as db:
        return unseen_instances(db)


def _shown(root: Path, resolved: Resolved, item: UnseenInstance) -> bool:
    """Say whether the bound account's complete listing has this instance."""
    proof = resolved.proof
    with installation(root) as tree, snapshot(tree) as db:
        bound = account_id(db, item.instance.provider)
    if (proof.provider, proof.account_id) != (item.instance.provider, bound):
        return False
    target = Target(item.instance, ResourceKind.INSTANCE)
    try:
        return resolved.port.observe(target, inventory=True) is Presence.LIVE
    except resolved.refusals:
        return False


def look_for_unseen(
    owner: WriterLock, access: StateAccess, resolve: Resolver
) -> tuple[UnseenInstance, ...]:
    """Record the first sighting of each listed instance, under the writer.

    Return those that were pending before the look.
    """
    pending = pending_unseen(owner.root)
    for item in pending:
        resolved = resolve(item.instance.provider)
        if resolved is None or not _shown(owner.root, resolved, item):
            continue
        stamp = local_evidence(owner.root).observed
        with (
            installation(owner.root, owner) as tree,
            change(tree.path, tree, stamp, resolved.proof) as db,
        ):
            record_sighting(db, item.instance, ResourceKind.INSTANCE, access.clock())
    return pending


def unseen_stops(
    before: Iterable[UnseenInstance],
    after: tuple[UnseenInstance, ...],
    tool: ToolIdentity,
) -> list[str]:
    """Say why unseen instances stop this rental: still pending, or just seen."""
    pending = {item.attempt_id for item in after}
    lines = [
        f"The provider has never shown {item}; it may exist and be billing. "
        "Nothing is rented while it is pending; check the provider's console. "
        f"{unseen_exits(tool, item.instance, misfit=item.misfit)}"
        for item in after
    ]
    lines += [
        f"The provider showed {item} for the first time; nothing was rented. "
        "Check it, then run the rental again"
        for item in before
        if item.attempt_id not in pending
    ]
    return lines
