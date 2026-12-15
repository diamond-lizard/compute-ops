#!/usr/bin/env python3
# Establish bound private state before the first authorised local mutation.
"""Return a verified stamp, never permission to send a provider request."""

from collections.abc import Callable

from vast_engine.state.bindings import VerifiedAccount, require_proof, verify_account
from vast_engine.state.database import initialize, snapshot
from vast_engine.state.filesystem_probe import sync_qualified_root
from vast_engine.state.installation import guarded_installation
from vast_engine.state.installation_guard import Guard, installation_guard
from vast_engine.state.layout import Status, inspect_layout
from vast_engine.state.locks import WriterLock
from vast_engine.state.publication_context import Destination, Storage
from vast_engine.state.publication_receipt import Switch
from vast_engine.state.publication_restart import reconcile
from vast_engine.state.publication_seal import initial
from vast_engine.state.publication_stage import reserve
from vast_engine.state.publication_switch import UncertainPublicationError, commit_stage
from vast_engine.state.recovery import require_normal
from vast_engine.state.schema import StateError
from vast_engine.state.transactions import Stamp, stamp


def _existing(guard: Guard, proof: VerifiedAccount) -> Stamp:
    with guarded_installation(guard) as active, snapshot(active) as db:
        verify_account(db, proof)
        require_normal(db)
        return stamp(db)


def ensure_bound(
    owner: WriterLock,
    storage: Storage,
    verify: Callable[[], VerifiedAccount | None],
) -> Stamp:
    """Prepare only a genuinely absent installation under continuous ownership."""
    root = owner.root
    with installation_guard(root, exclusive=owner, prepare=True) as guard:
        before = inspect_layout(guard)
        if before.status not in (Status.ABSENT, Status.MANAGED):
            message = f"State lost or interrupted at {root}; inspect before writing"
            raise StateError(message)
    proof = require_proof(verify())
    if proof.provider != "vast":
        message = "First use requires verified Vast inventory ownership"
        raise StateError(message)
    with installation_guard(root, exclusive=owner) as guard:
        if inspect_layout(guard) != before:
            message = "Installation changed during verification; repeat preflight"
            raise StateError(message)
        job = storage.checked(guard)
        if before.status is Status.MANAGED:
            return _existing(guard, proof)
        stage = reserve(job, Destination(None, None, None))
        with guarded_installation(guard, owner, stage=stage.name) as grant:
            created = initialize(grant.path, grant, proof)
        return commit_stage(job, stage, initial(created, proof))


def _settle(guard: Guard, storage: Storage, plan: Switch) -> Stamp | None:
    """Keep a failed final receipt replacement or removal explicitly uncertain."""
    try:
        return reconcile(storage.checked(guard), plan)
    except OSError as error:
        message = f"Cannot confirm publication at {guard.root}; inspect state"
        raise UncertainPublicationError(message) from error


def finish_publication(owner: WriterLock, storage: Storage) -> Stamp | None:
    """Resolve an interrupted switch locally without replaying the original request."""
    with installation_guard(owner.root, exclusive=owner) as guard:
        layout = inspect_layout(guard)
        if isinstance(layout.receipt, Switch):
            return _settle(guard, storage, layout.receipt)
        if layout.stage is not None:
            message = "No proven switch to finish; preserve state for inspection"
            raise StateError(message)
        # A visible receipt replacement or unlink may have missed its final sync.
        try:
            sync_qualified_root(guard, storage.fs, storage.anchors)
        except (OSError, StateError) as error:
            message = f"Cannot confirm publication durability at {owner.root}: {error}"
            raise UncertainPublicationError(message) from error
        if layout.status is Status.LOST or inspect_layout(guard) != layout:
            message = "Lost or changed installation; preserve state for inspection"
            raise StateError(message)
        if layout.active is None:
            return None
        with guarded_installation(guard) as active, snapshot(active) as db:
            return stamp(db)
