#!/usr/bin/env python3
# Compose disposable publication storage and independent recovery snapshots.
"""Only test roots use temporary storage as the supplied qualification anchor."""

import os
from contextlib import ExitStack
from typing import TYPE_CHECKING

from state_support import ACCOUNT

from vast_engine.state.database import snapshot
from vast_engine.state.filesystem import Filesystem, native_filesystem
from vast_engine.state.filesystem_sync import Anchor
from vast_engine.state.installation import guarded_installation
from vast_engine.state.installation_guard import installation_guard
from vast_engine.state.layout import inspect_layout
from vast_engine.state.lock_descriptors import descriptor
from vast_engine.state.locks import writer
from vast_engine.state.managed_paths import directory_identity
from vast_engine.state.publication_context import Destination, Storage
from vast_engine.state.publication_copy import CopyInput, prepare_copy
from vast_engine.state.publication_files import pin_inventory
from vast_engine.state.publication_receipt import Stable
from vast_engine.state.publication_stage import Stage, reserve
from vast_engine.state.publication_switch import commit_stage
from vast_engine.state.publication_tree import pin
from vast_engine.state.recovery import RestoreReceipt

if TYPE_CHECKING:
    from pathlib import Path

    from vast_engine.state.publication_io import Publication
    from vast_engine.state.publication_seal import Evidence
    from vast_engine.state.transactions import Stamp


def storage(anchor: Path, fs: Filesystem | None = None) -> Storage:
    """Verify actual native capabilities on the test filesystem only."""
    native = native_filesystem() if fs is None else fs
    with descriptor(anchor, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW) as fd:
        location = Anchor(anchor, directory_identity(fd), native.mount(fd))
    return Storage(native, (location,))


def candidate(job: Publication, expected: Stamp) -> tuple[Stage, Evidence]:
    """Derive an independent source from the original, still live snapshot."""
    guard = job.guard
    layout = inspect_layout(guard)
    assert isinstance(layout.receipt, Stable)
    assert layout.receipt.current == expected.installation_id
    with guarded_installation(guard) as live, snapshot(live) as db:
        with ExitStack() as stack:
            tree = pin(stack, job, "active")
            pins = pin_inventory(tree)
            inode = directory_identity(tree.fd)
        old = Destination(layout.receipt, expected, inode)
        stage = reserve(job, old)
        incoming = CopyInput(db, expected, ACCOUNT, RestoreReceipt("copy", 100), pins)
        facts = prepare_copy(job, stage, incoming)
        _copy_pins(job, stage, facts)
    return stage, facts


def _copy_pins(job: Publication, stage: Stage, expected: Evidence) -> None:
    source = job.guard.root / "active" / "known-hosts"
    with ExitStack() as stack:
        folder = pin(stack, job, stage.name).child(stack, "known-hosts")
        for name, _, _ in expected.pins:
            job.write(folder.fd, name, (source / name).read_bytes())


def publish_copy(root: Path, expected: Stamp, media: Storage) -> Stamp:
    """Perform the private populated exchange on a disposable installation."""
    with writer(root) as owner, installation_guard(root, exclusive=owner) as guard:
        job = media.checked(guard)
        stage, facts = candidate(job, expected)
        return commit_stage(job, stage, facts)
