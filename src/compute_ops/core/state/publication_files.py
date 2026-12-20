#!/usr/bin/env python3
# Check and fingerprint the entire managed pin namespace without parsing host keys.
"""Keep SQL provenance and observed bytes independent, including missing files."""

import os
from contextlib import ExitStack
from hashlib import file_digest
from typing import TYPE_CHECKING

from compute_ops.core.state.managed_paths import open_existing, verify_file
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.state.publication_seal import Pins
    from compute_ops.core.state.publication_tree import Tree


def pin_inventory(tree: Tree) -> Pins:
    """Record exact slot names, sizes and file digests without raw key material."""
    with ExitStack() as stack:
        pins = tree.child(stack, "known-hosts")
        return tuple(_digest(pins, name) for name in sorted(pins.files()))


def _digest(pins: Tree, name: str) -> tuple[str, int, bytes]:
    with ExitStack() as files:
        fd = open_existing(files, pins.fd, name)
        pins.job.fs.require_mount(fd, pins.job.mount)
        size = os.fstat(fd).st_size
        with os.fdopen(fd, "rb", closefd=False) as stream:
            digest = file_digest(stream, "sha256").digest()
        verify_file(pins.fd, name, fd)
        return name, size, digest


def require_no_executions(tree: Tree) -> None:
    """Never install or reconstruct operation lock objects from a snapshot."""
    with ExitStack() as stack:
        folder = tree.child(stack, "operations")
        with os.scandir(folder.fd) as entries:
            occupied = next(entries, None) is not None
        if occupied:
            message = "Incoming installation contains execution objects"
            raise StateError(message)
