#!/usr/bin/env python3
# Establish bound private state before the first authorised local mutation.
"""Return a verified stamp, never permission to send a provider request."""

from typing import TYPE_CHECKING

from compute_ops.core.state.bindings import require_proof, verify_account
from compute_ops.core.state.database import initialize, snapshot
from compute_ops.core.state.filesystem_probe import sync_qualified_root
from compute_ops.core.state.installation import guarded_installation
from compute_ops.core.state.installation_guard import Guard, installation_guard
from compute_ops.core.state.layout import Status
from compute_ops.core.state.publication_context import Destination, Storage
from compute_ops.core.state.publication_receipt import Switch
from compute_ops.core.state.publication_restart import reconcile
from compute_ops.core.state.publication_seal import initial
from compute_ops.core.state.publication_stage import reserve
from compute_ops.core.state.publication_switch import commit_stage, confirming
from compute_ops.core.state.recovery import require_normal
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.state_root import bindings
from compute_ops.core.state.transactions import Stamp, stamp
from compute_ops.core.state.tree_access import classify

if TYPE_CHECKING:
    from compute_ops.core.state.bindings import VerifyOwner
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.providers.base.verified_account import VerifiedAccount


def _existing(guard: Guard, proof: VerifiedAccount) -> Stamp:
    with guarded_installation(guard) as active, snapshot(active) as db:
        verify_account(db, proof)
        require_normal(db)
        return stamp(db)


def ensure_bound(
    owner: WriterLock,
    storage: Storage,
    verify: VerifyOwner,
) -> Stamp:
    """Prepare only a genuinely absent installation under continuous ownership."""
    root = owner.root
    if bindings(root, storage) != owner.evidence:
        message = "Protected inputs must match creating writer admission"
        raise StateError(message)
    with installation_guard(root, exclusive=owner, prepare=True) as guard:
        before = classify(guard)
        if before.status not in (Status.ABSENT, Status.MANAGED):
            message = f"State lost or interrupted at {root}; inspect before writing"
            raise StateError(message)
    proof = require_proof(verify())
    if proof.provider != "vast":
        message = "First use requires verified Vast inventory ownership"
        raise StateError(message)
    with installation_guard(root, exclusive=owner) as guard:
        if classify(guard) != before:
            message = "Installation changed during verification; repeat preflight"
            raise StateError(message)
        job = storage.checked(guard)
        if before.status is Status.MANAGED:
            return _existing(guard, proof)
        stage = reserve(job, Destination(None, None, None))
        with guarded_installation(guard, owner, stage=stage) as grant:
            created = initialize(grant.path, grant, proof)
        return commit_stage(job, stage, initial(created, proof))


def _settle(
    guard: Guard, storage: Storage, plan: Switch, active: str | None
) -> Stamp | None:
    with confirming(guard.root, switched=active == plan.incoming):
        return reconcile(storage.checked(guard), plan)


def finish_publication(owner: WriterLock, storage: Storage) -> Stamp | None:
    """Resolve an interrupted switch locally without replaying the original request."""
    with installation_guard(owner.root, exclusive=owner) as guard:
        layout = classify(guard)
        if isinstance(layout.receipt, Switch):
            return _settle(guard, storage, layout.receipt, layout.active)
        if layout.stage is not None:
            message = "No proven switch to finish; preserve state for inspection"
            raise StateError(message)
        # A visible receipt replacement or unlink may have missed its final sync.
        with confirming(guard.root):
            sync_qualified_root(guard, storage.fs, storage.anchors)
        if layout.status is Status.LOST or classify(guard) != layout:
            message = "Lost or changed installation; preserve state for inspection"
            raise StateError(message)
        if layout.active is None:
            return None
        with (
            confirming(guard.root),
            guarded_installation(guard) as active,
            snapshot(active) as db,
        ):
            return stamp(db)
