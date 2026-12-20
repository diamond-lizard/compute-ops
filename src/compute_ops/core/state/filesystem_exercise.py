#!/usr/bin/env python3
# Exercise exclusive creation, refusal and exchange renames in a scratch tree.
"""Probe publication primitives at one root without touching published state."""

import os
from contextlib import ExitStack
from typing import TYPE_CHECKING
from uuid import uuid4

from compute_ops.core.state.managed_paths import pin_directory
from compute_ops.core.state.native_rename import Move
from compute_ops.core.state.probe_entries import ProbeRoot, Sample
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.state.installation_guard import Guard


def _sample(root: ProbeRoot, name: str, files: ExitStack) -> Sample:
    os.mkdir(name, mode=0o700, dir_fd=root.fd)
    fd = pin_directory(files, root.path / name, root.fd)
    root.fs.require_mount(fd, root.mount)
    return Sample(root, fd)


def _collision(first: Sample, second: Sample, left: str, right: str) -> None:
    root = first.root
    try:
        root.fs.rename(root.fd, left, right, Move.EXCLUSIVE)
    except FileExistsError:
        first.verify(left, b"first")
        second.verify(right, b"")
    else:
        message = "Filesystem failed to reject an existing publication target"
        raise StateError(message)


def _require_missing(parent: int, name: str) -> None:
    with os.scandir(parent) as files:
        present = any(item.name == name for item in files)
    if present:
        message = "Filesystem left the source name after publication"
        raise StateError(message)


def exercise(root: ProbeRoot, guard: Guard) -> None:
    """Create, collide, publish and exchange three probe directories."""
    prefix = f".publication-check-{uuid4().hex}"
    names = (prefix + "-a", prefix + "-b", prefix + "-c")
    left, right, final = names
    with ExitStack() as files, ExitStack() as cleanup:
        cleanup.callback(root.fs.sync_directory, root.fd)
        first = _sample(root, left, files)
        cleanup.callback(first.remove, names)
        second = _sample(root, right, files)
        cleanup.callback(second.remove, names)
        first.populate(files, b"first")
        _collision(first, second, left, right)
        root.fs.switch(guard, left, final, Move.EXCLUSIVE)
        _require_missing(root.fd, left)
        first.verify(final, b"first")
        second.populate(files, b"second")
        root.fs.switch(guard, final, right, Move.EXCHANGE)
        first.verify(right, b"first")
        second.verify(final, b"second")
