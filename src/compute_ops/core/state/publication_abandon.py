#!/usr/bin/env python3
# Remove an unpublished stage this writer reserved, proving ownership first.
"""Never delete a stage that was not reserved by the current writer."""

from contextlib import ExitStack
from typing import TYPE_CHECKING

from compute_ops.core.state.layout import inspect_layout
from compute_ops.core.state.layout_entries import STAGE
from compute_ops.core.state.publication_disposal import (
    child_trees,
    empty_tree,
    remove_tree,
)
from compute_ops.core.state.publication_receipt import Switch
from compute_ops.core.state.publication_tree import pin
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.state.publication_io import Publication


def abandon(job: Publication, token: str, inode: tuple[int, int]) -> None:
    """Remove a never-published stage that this writer reserved, or change nothing.

    Ownership must be proven three ways: the writer reserved this token and
    inode, no switch receipt names a stage, and the pinned directory is that
    inode. Every entry is validated before the first unlink; an unknown entry,
    an overlap with a protected input or any mismatch refuses and keeps the
    whole tree.
    """
    owner = job.guard.require_exclusive()
    owner.activity.require_stage(token, inode)
    layout = inspect_layout(job.guard)
    if layout.stage != token or isinstance(layout.receipt, Switch):
        message = "Staging directory is not an unpublished reservation; kept"
        raise StateError(message)
    with ExitStack() as stack:
        tree = pin(stack, job, STAGE + token)
        tree.require_inode(inode)
        contents = tree.files()
        children = child_trees(stack, tree)
        for child, files in children:
            empty_tree(child, files)
            remove_tree(tree.fd, child)
        empty_tree(tree, contents)
        remove_tree(job.root, tree)
