#!/usr/bin/env python3
# Qualify one local filesystem and capture a specific outgoing installation.
"""Keep paths supplied by the caller out of the namespace transition itself."""

import os
from contextlib import ExitStack
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.filesystem_probe import qualify
from compute_ops.core.state.layout import inspect_layout
from compute_ops.core.state.layout_entries import GUARD, WRITER
from compute_ops.core.state.lock_descriptors import descriptor
from compute_ops.core.state.managed_paths import private_file, verify_file
from compute_ops.core.state.publication_check import verify_outgoing
from compute_ops.core.state.publication_disposal import check_disposal
from compute_ops.core.state.publication_inputs import Protection
from compute_ops.core.state.publication_io import Publication
from compute_ops.core.state.publication_tree import pin
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.filesystem import Filesystem
    from compute_ops.core.state.filesystem_sync import Anchor
    from compute_ops.core.state.installation_guard import Guard
    from compute_ops.core.state.publication_inputs import Inspect
    from compute_ops.core.state.publication_receipt import Stable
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
        _sync_locks(job)
        return job


def _sync_locks(job: Publication) -> None:
    for name in (WRITER, GUARD):
        private_file(job.root, name)
        flags = os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK
        with descriptor(name, flags, directory=job.root) as fd:
            verify_file(job.root, name, fd)
            job.fs.require_mount(fd, job.mount)
            job.fs.sync_file(fd)
    job.fs.sync_directory(job.root)


@dataclass(frozen=True, slots=True)
class Destination:
    """Distinguish an absent target, prior loss and a current outgoing tree."""

    previous: Stable | None
    active: Stamp | None
    inode: tuple[int, int] | None

    def verify(self, job: Publication, token: str | None) -> None:
        """Check the outgoing mapping and stamp again before receipt publication."""
        layout = inspect_layout(job.guard)
        old = self.active.installation_id if self.active is not None else None
        if (layout.receipt, layout.active, layout.stage) != (self.previous, old, token):
            message = "Publication destination changed; repeat inspection"
            raise StateError(message)
        job.protect("active")
        if self.active is not None:
            _outgoing(job, self.inode)
            verify_outgoing(job, self.active)


def _outgoing(job: Publication, expected: tuple[int, int] | None) -> None:
    with ExitStack() as stack:
        tree = pin(stack, job, "active")
        if expected is None:
            message = "Missing outgoing directory identity"
            raise StateError(message)
        tree.require_inode(expected)
        check_disposal(tree)
