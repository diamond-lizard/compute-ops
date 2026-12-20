#!/usr/bin/env python3
# Prove sibling operations on disposable directories before touching active state.
"""Check actual namespace effects under the exclusive installation guard."""

from typing import TYPE_CHECKING

from compute_ops.core.state.filesystem_exercise import exercise
from compute_ops.core.state.filesystem_sync import Anchor, sync_chain
from compute_ops.core.state.probe_entries import ProbeRoot
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.state.filesystem import Filesystem, Mount
    from compute_ops.core.state.installation_guard import Guard


def probe_filesystem(guard: Guard, fs: Filesystem) -> Mount:
    """Prove capability at this root, not the durability or locality of its media."""
    owner = guard.require_exclusive()
    owner.activity.require_idle()
    parent = guard.directory()
    try:
        mount = fs.mount(parent)
        exercise(ProbeRoot(guard.root, parent, mount, fs), guard)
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
