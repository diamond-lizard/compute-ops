#!/usr/bin/env python3
# Compose disposable publication storage and independent recovery snapshots.
"""Only test roots use temporary storage as the supplied qualification anchor."""

import os
from contextlib import ExitStack
from typing import TYPE_CHECKING

from state_support import ACCOUNT

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.filesystem import Filesystem, native_filesystem
from compute_ops.core.state.filesystem_sync import Anchor
from compute_ops.core.state.installation import guarded_installation
from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.layout import inspect_layout
from compute_ops.core.state.lock_descriptors import descriptor
from compute_ops.core.state.locks import writer
from compute_ops.core.state.managed_paths import directory_identity
from compute_ops.core.state.publication_context import Destination, Storage
from compute_ops.core.state.publication_copy import CopyInput, prepare_copy
from compute_ops.core.state.publication_files import pin_inventory
from compute_ops.core.state.publication_receipt import Stable
from compute_ops.core.state.publication_stage import Stage, reserve
from compute_ops.core.state.publication_switch import commit_stage
from compute_ops.core.state.publication_tree import pin
from compute_ops.core.state.recovery import RestoreReceipt

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.publication_io import Publication
    from compute_ops.core.state.publication_seal import Evidence
    from compute_ops.core.state.transactions import Stamp
    from compute_ops.providers.base.verified_account import VerifiedAccount


def storage(anchor: Path, fs: Filesystem | None = None) -> Storage:
    """Verify actual native capabilities on the test filesystem only."""
    native = native_filesystem() if fs is None else fs
    with descriptor(anchor, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW) as fd:
        location = Anchor(anchor, directory_identity(fd), native.mount(fd))
    return Storage(native, (location,))


def candidate(
    job: Publication, expected: Stamp, account: VerifiedAccount = ACCOUNT
) -> tuple[Stage, Evidence]:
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
        receipt = RestoreReceipt("copy", 100)
        incoming = CopyInput(db, expected, account, receipt, pins)
        facts = prepare_copy(job, stage, incoming)
        _copy_pins(job, stage, facts)
    return stage, facts


def _copy_pins(job: Publication, stage: Stage, expected: Evidence) -> None:
    source = job.guard.root / "active" / "known-hosts"
    with ExitStack() as stack:
        folder = pin(stack, job, stage.name).child(stack, "known-hosts")
        for name, _, _ in expected.pins:
            job.write(folder.fd, name, (source / name).read_bytes())


def publish_copy(
    root: Path, expected: Stamp, media: Storage, account: VerifiedAccount = ACCOUNT
) -> Stamp:
    """Perform the private populated exchange on a disposable installation."""
    with writer(root) as owner, installation_guard(root, exclusive=owner) as guard:
        job = media.checked(guard)
        stage, facts = candidate(job, expected, account)
        return commit_stage(job, stage, facts)
