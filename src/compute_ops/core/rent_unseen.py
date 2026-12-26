#!/usr/bin/env python3
# Imported by rent preparation and admission: look for each pending unseen instance.
"""A rental first looks for each one; an acknowledged delete may then settle it."""

from typing import TYPE_CHECKING, NamedTuple

from compute_ops.core.deletion_port import Target
from compute_ops.core.destroy_disposal import dispose_pin
from compute_ops.core.rent_unseen_stops import pending_unseen
from compute_ops.core.state.bindings import account_id
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.core.state.installation import installation
from compute_ops.core.state.operation_effects import Absence
from compute_ops.core.state.operation_write import Decision
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.send_first import absence_settles
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.core.unseen_settled import note_shown, settle_saying
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.destroy_resume_results import Resolved, Resolver
    from compute_ops.core.progress_preference import ProgressPreference
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.unseen_instances import UnseenInstance
    from compute_ops.core.state_access import StateAccess


class Looked(NamedTuple):
    """Those pending before the look, and a settled one's pin failure, if any."""

    before: tuple[UnseenInstance, ...]
    failed: Exception | None


def _listed(root: Path, resolved: Resolved, item: UnseenInstance) -> Presence:
    """Read the bound account's complete listing; unreadable is unknown."""
    proof = resolved.proof
    with installation(root) as tree, snapshot(tree) as db:
        bound = account_id(db, item.instance.provider)
    if (proof.provider, proof.account_id) != (item.instance.provider, bound):
        return Presence.UNKNOWN
    target = Target(item.instance, ResourceKind.INSTANCE)
    try:
        return resolved.port.observe(target, inventory=True)
    except resolved.refusals:
        return Presence.UNKNOWN


def _look(
    owner: WriterLock,
    access: StateAccess,
    resolve: Resolver,
    item: UnseenInstance,
    progress: ProgressPreference | None,
) -> Exception | None:
    """Look one instance up; return why a settled one's pin was not removed."""
    resolved = resolve(item.instance.provider)
    if resolved is None:
        return None
    seen, kind = _listed(owner.root, resolved, item), ResourceKind.INSTANCE
    proof = resolved.proof
    if seen is Presence.LIVE:
        note_shown(owner, proof, item.instance, access.clock())
    sighted = proof.sees_every_instance
    if seen is not Presence.ABSENT or not absence_settles(
        owner.root, item.instance, kind, sighted=sighted
    ):
        return None
    decision = Decision(local_evidence(owner.root).observed, proof, access.clock())
    gone = Absence(TargetCheck(item.instance, kind, seen))
    settle_saying(owner, decision, gone, progress)
    try:
        dispose_pin(owner, proof, item.instance, kind, access.clock())
    except (StateError, OSError) as error:
        return error
    return None


def look_for_unseen(
    owner: WriterLock,
    access: StateAccess,
    resolve: Resolver,
    progress: ProgressPreference | None = None,
) -> Looked:
    """Look each pending instance up in its listing, under the writer.

    Record the first sighting of a listed one. Settle as deleted one which the
    listing omits, where its delete was acknowledged, the key sees every
    instance and its record fits. A failure to remove a settled one's pin does
    not stop this; the caller raises it once earlier work is done.
    """
    before = pending_unseen(owner.root)
    failures = [_look(owner, access, resolve, item, progress) for item in before]
    return Looked(before, next((item for item in failures if item), None))
