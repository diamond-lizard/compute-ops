#!/usr/bin/env python3
# Write the verified private pin copies into a restore stage, then inventory it.
"""The staged bytes are the very copies the local reader examined."""

from contextlib import ExitStack
from typing import TYPE_CHECKING

from compute_ops.core.state.pin_paths import KNOWN_HOSTS
from compute_ops.core.state.publication_files import pin_inventory
from compute_ops.core.state.publication_tree import pin
from compute_ops.core.state.restore_stage_private import CHANGED, PRIVATE, read_checked

if TYPE_CHECKING:
    from compute_ops.core.state.backup_manifest_records import PinRecord
    from compute_ops.core.state.publication_io import Publication
    from compute_ops.core.state.publication_seal import Pins
    from compute_ops.core.state.publication_stage import Stage
    from compute_ops.core.state.restore_verify_workspace import Workspace


def copy_pins(
    job: Publication,
    stage: Stage,
    space: Workspace,
    preserved: tuple[PinRecord, ...],
) -> None:
    """Write each private copy into the stage's known-hosts as a new private file.

    The bytes are read from the private copies the local reader examined and
    checked against the manifest again before they are written. The stage
    must still be the reserved directory.
    """
    if not preserved:
        return
    with ExitStack() as stack:
        tree = pin(stack, job, stage.name)
        tree.require_inode(stage.inode)
        folder = tree.child(stack, KNOWN_HOSTS)
        for record in preserved:
            data = read_checked(space.fd, PRIVATE + record.slot, record, CHANGED)
            job.write(folder.fd, record.slot, data)


def staged_pins(job: Publication, stage: Stage) -> Pins:
    """Reread the stage's known-hosts files: names, sizes and SHA-256 digests."""
    with ExitStack() as stack:
        tree = pin(stack, job, stage.name)
        tree.require_inode(stage.inode)
        return pin_inventory(tree)
