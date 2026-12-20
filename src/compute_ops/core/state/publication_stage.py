#!/usr/bin/env python3
# Reserve and seal a fresh, never-live installation on the target filesystem.
"""Stop on ambiguous residue; never adopt a stage by name or by age."""

import os
from contextlib import ExitStack
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING
from uuid import uuid4

from compute_ops.core.state.installation import guarded_installation
from compute_ops.core.state.layout_entries import MARKER, STAGE
from compute_ops.core.state.managed_paths import directory_identity
from compute_ops.core.state.publication_check import verify_incoming
from compute_ops.core.state.publication_receipt import Phase, Switch, marker
from compute_ops.core.state.publication_sync import checkpoint, sync_stage
from compute_ops.core.state.publication_tree import CHILDREN, pin

if TYPE_CHECKING:
    from compute_ops.core.state.publication_context import Destination
    from compute_ops.core.state.publication_io import Publication
    from compute_ops.core.state.publication_seal import Evidence


@dataclass(frozen=True, slots=True)
class Stage:
    """Reserve a particular directory, never a free-form destination path."""

    token: str
    inode: tuple[int, int]
    destination: Destination

    @property
    def name(self) -> str:
        """Return the canonical sibling name."""
        return STAGE + self.token

    def plan(self, facts: Evidence) -> Switch:
        """Bind the independent expected contents to the switch receipt."""
        old = self.destination.previous
        active = self.destination.active
        proposal = Switch(
            Phase.PREPARED,
            old.current if old is not None else None,
            active.installation_id if active is not None else None,
            facts.stamp.installation_id,
            self.token,
            "",
        )
        return replace(proposal, seal=facts.seal(proposal))


def reserve(job: Publication, destination: Destination) -> Stage:
    """Create exactly one new private stage before building its database."""
    destination.verify(job, None)
    token = uuid4().hex
    name = STAGE + token
    job.protect(name)
    os.mkdir(name, mode=0o700, dir_fd=job.root)
    with ExitStack() as stack:
        tree = pin(stack, job, name)
        for child in CHILDREN:
            os.mkdir(child, mode=0o700, dir_fd=tree.fd)
        stage = Stage(token, directory_identity(tree.fd), destination)
    job.guard.require_exclusive().activity.reserve_stage(stage.token, stage.inode)
    return stage


def seal(job: Publication, stage: Stage, plan: Switch) -> None:
    """Compare expected contents before independent close and bottom-up sync."""
    owner = job.guard.require_exclusive()
    with ExitStack() as stack:
        tree = pin(stack, job, stage.name)
        tree.require_inode(stage.inode)
        job.write(tree.fd, MARKER, marker(plan.incoming))
        verify_incoming(tree, plan)
    with guarded_installation(job.guard, owner, stage=stage) as grant:
        checkpoint(grant)
    with ExitStack() as stack:
        tree = pin(stack, job, stage.name)
        tree.require_inode(stage.inode)
        sync_stage(tree)
