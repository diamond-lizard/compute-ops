#!/usr/bin/env python3
# Prove sibling operations on disposable directories before touching active state.
"""Check actual namespace effects under the exclusive installation guard."""

import os
from contextlib import ExitStack
from uuid import uuid4

from vast_engine.state.filesystem import Filesystem, Mount
from vast_engine.state.filesystem_sync import Anchor, sync_chain
from vast_engine.state.installation_guard import Guard
from vast_engine.state.managed_paths import pin_directory
from vast_engine.state.native_rename import Move
from vast_engine.state.probe_entries import ProbeRoot, Sample
from vast_engine.state.schema import StateError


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


def _exercise(root: ProbeRoot, guard: Guard) -> None:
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


def _require_missing(parent: int, name: str) -> None:
    with os.scandir(parent) as files:
        present = any(item.name == name for item in files)
    if present:
        message = "Filesystem left the source name after publication"
        raise StateError(message)


def probe_filesystem(guard: Guard, fs: Filesystem) -> Mount:
    """Prove capability at this root, not the durability or locality of its media."""
    owner = guard.require_exclusive()
    owner.activity.require_idle()
    parent = guard.directory()
    try:
        mount = fs.mount(parent)
        _exercise(ProbeRoot(guard.root, parent, mount, fs), guard)
        fs.require_mount(guard.directory(), mount)
    except OSError as error:
        message = f"Cannot prove atomic publication at {guard.root}: {error.strerror}"
        raise StateError(message) from error
    return mount


def sync_qualified_root(
    guard: Guard, fs: Filesystem, local_anchors: tuple[Anchor, ...]
) -> None:
    """Confirm root durability without performing any namespace operations."""
    guard.require_exclusive().activity.require_idle()
    current = fs.mount(guard.directory())
    for anchor in local_anchors:
        if current == anchor.mount and guard.root.is_relative_to(anchor.path):
            sync_chain(guard, anchor, fs)
            return
    message = f"No qualified durable local filesystem for {guard.root}"
    raise StateError(message)


def qualify(guard: Guard, fs: Filesystem, local_anchors: tuple[Anchor, ...]) -> Mount:
    """Require a matching, independently qualified local mount before probing."""
    sync_qualified_root(guard, fs, local_anchors)
    return probe_filesystem(guard, fs)
