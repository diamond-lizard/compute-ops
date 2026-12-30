#!/usr/bin/env python3
# Write guest mount table lines, and the decoded mounts expected from them.
"""Lines in the shape of ``/proc/self/mountinfo``."""

from pathlib import PurePosixPath

from compute_ops.providers.base.provider_inventory import GuestMount
from compute_ops.providers.base.provider_observation import ExactMatch


def row(source: str, point: str, root: str = "/", tags: str = "shared:1 ") -> str:
    """Return one mountinfo line, with its optional fields."""
    return f"36 25 8:1 {root} {point} rw,relatime {tags}- ext4 {source} rw\n"


def mount(path: str, source: str, root: str = "/") -> ExactMatch[GuestMount]:
    """Return the exact observation of one decoded mount."""
    return ExactMatch(GuestMount(path=PurePosixPath(path), source=source, root=root))


SAMPLE = (
    row("overlay", "/root", tags="")
    + row("/dev/vdb1", "/volume", tags="shared:1 master:2 ")
    + row("/dev/vdb2", "/mnt/a\\040b")
    + row("/dev/vdb3", "/data/tab\\011x")
    + row("/dev/vdb4", "/data/line\\012x")
    + row("/dev/vdb5", "/data/back\\134slash")
    + row("/dev/disk\\040one", "/disk")
)
