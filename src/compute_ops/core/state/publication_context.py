#!/usr/bin/env python3
# Qualify one local filesystem and capture a specific outgoing installation.
"""Keep paths supplied by the caller out of the namespace transition itself."""

import os
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from compute_ops.core.state.filesystem_probe import qualify
from compute_ops.core.state.layout import inspect_layout
from compute_ops.core.state.publication_inputs import Protection
from compute_ops.core.state.publication_io import Publication
from compute_ops.core.state.publication_locks import sync_locks
from compute_ops.core.state.publication_outgoing import check_outgoing
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.filesystem import Filesystem
    from compute_ops.core.state.filesystem_sync import Anchor
    from compute_ops.core.state.installation_guard import Guard
    from compute_ops.core.state.publication_inputs import Inspect
    from compute_ops.core.state.publication_receipt import Stable
    from compute_ops.core.state.restore_witness import Uninspected
    from compute_ops.core.state.transactions import Stamp


@dataclass(frozen=True, slots=True)
class Storage:
    """Require explicit filesystem qualification; no implicit deployment defaults."""

    fs: Filesystem
    anchors: tuple[Anchor, ...]
    protected: tuple[Path, ...] = ()
    input_stat: Inspect = os.stat

    def checked(self, guard: Guard) -> Publication:
        """Qualify actual operations and persist the stable coordination entries."""
        inputs = Protection.capture(guard.root, self.protected, self.input_stat)
        admitted = guard.require_exclusive().evidence
        if admitted is not None and admitted != inputs:
            message = "Protected inputs changed after writer admission"
            raise StateError(message)
        mount = qualify(guard, self.fs, self.anchors)
        job = Publication(guard, self.fs, mount, inputs)
        if inputs.identities and (receipt := inspect_layout(guard).receipt):
            job.require_receipt(receipt)
        sync_locks(job)
        return job


@dataclass(frozen=True, slots=True)
class Destination:
    """Distinguish an absent target, prior loss and a current outgoing tree.

    ``uninspected`` is set only for a managed tree whose database was not read:
    the caller acknowledged exactly this witnessed scope. It is never a way to
    skip checking a readable tree, which keeps its ``active`` stamp.
    """

    previous: Stable | None
    active: Stamp | None
    inode: tuple[int, int] | None
    uninspected: Uninspected | None = field(default=None, kw_only=True)

    def __post_init__(self) -> None:
        """Require an acknowledged blind tree to be fully identified."""
        blind = self.uninspected
        if blind is None:
            return
        current = self.previous.current if self.previous is not None else None
        if (
            self.active is not None
            or self.inode != blind.inode
            or current != blind.installation_id
        ):
            message = "Uninspected destination needs its marker, inode and receipt"
            raise StateError(message)

    @property
    def outgoing(self) -> str | None:
        """Return the outgoing installation identity, read or only witnessed."""
        if self.active is not None:
            return self.active.installation_id
        return None if self.uninspected is None else self.uninspected.installation_id

    def verify(self, job: Publication, token: str | None) -> None:
        """Check the outgoing mapping and stamp again before receipt publication."""
        layout = inspect_layout(job.guard)
        old = self.outgoing
        if (layout.receipt, layout.active, layout.stage) != (self.previous, old, token):
            message = "Publication destination changed; repeat inspection"
            raise StateError(message)
        job.protect("active")
        check_outgoing(job, self.inode, self.active, self.uninspected)
