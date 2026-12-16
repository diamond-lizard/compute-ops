#!/usr/bin/env python3
# Remove only receipt-identified private stages and proven superseded trees.
"""Validate all entries before starting, preserve the marker until last."""

import os
from contextlib import ExitStack
from typing import TYPE_CHECKING

from vast_engine.state.layout_entries import MARKER, STAGE
from vast_engine.state.managed_paths import entry, private_file, verify_directory
from vast_engine.state.publication_tree import CHILDREN, Tree, pin
from vast_engine.state.schema import StateError

if TYPE_CHECKING:
    from vast_engine.state.publication_io import Publication
    from vast_engine.state.publication_receipt import Switch


def _unlink(tree: Tree, name: str, expected: os.stat_result) -> None:
    if not os.path.samestat(private_file(tree.fd, name), expected):
        message = f"Refusing to unlink changed installation entry {name}"
        raise StateError(message)
    os.unlink(name, dir_fd=tree.fd)


def _remove(parent: int, tree: Tree) -> None:
    name = tree.path.name
    verify_directory(tree.path, tree.fd)
    if not os.path.samestat(entry(parent, name), os.fstat(tree.fd)):
        message = f"Cannot identify superseded directory {tree.path}"
        raise StateError(message)
    os.rmdir(name, dir_fd=parent)
    tree.job.fs.sync_directory(parent)


def _empty(child: Tree, contents: dict[str, os.stat_result]) -> None:
    for name, info in contents.items():
        _unlink(child, name, info)
    child.job.fs.sync_directory(child.fd)


def _children(
    stack: ExitStack, tree: Tree
) -> list[tuple[Tree, dict[str, os.stat_result]]]:
    found = []
    with os.scandir(tree.fd) as entries:
        names = {item.name for item in entries}
    for name in CHILDREN:
        if name in names:
            child = tree.child(stack, name)
            found.append((child, child.files()))
    return found


def check_disposal(tree: Tree) -> None:
    """Refuse unknown contents before switching a populated destination."""
    with ExitStack() as stack:
        tree.files()
        _children(stack, tree)


def discard(job: Publication, receipt: Switch, expected: str) -> None:
    """Remove only the witnessed tree at T, never the active namespace."""
    job.require_receipt(receipt)
    with ExitStack() as stack:
        tree = pin(stack, job, STAGE + receipt.token)
        tree.require_marker(expected)
        contents = tree.files()
        children = _children(stack, tree)
        marker = contents.pop(MARKER)
        for child, files in children:
            _empty(child, files)
            _remove(tree.fd, child)
        _empty(tree, contents)
        tree.require_marker(expected)
        job.require_receipt(receipt)
        _unlink(tree, MARKER, marker)
        job.fs.sync_directory(tree.fd)
        _remove(job.root, tree)
