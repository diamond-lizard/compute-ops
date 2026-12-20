#!/usr/bin/env python3
# Build Filesystem variants that observe or disturb pin copies in tests.
"""Explicit injected faults on real descriptors; nothing is patched."""

from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.state.filesystem import Filesystem

type Calls = list[tuple[str, str]]


def leaf(fd: int) -> str:
    """Name an open descriptor's file (Linux)."""
    return Path(f"/proc/self/fd/{fd}").readlink().name


def crossing(real: Filesystem) -> Filesystem:
    """Report the staged known-hosts directory as a different mount."""

    def identify(fd: int) -> int:
        return real.identify(fd) + (leaf(fd) == "known-hosts")

    return replace(real, identify=identify)


def recording(real: Filesystem) -> tuple[Filesystem, Calls]:
    """Record each file and directory sync by name, then perform it."""
    calls: Calls = []

    def sync_file(fd: int) -> None:
        calls.append(("file", leaf(fd)))
        real.sync_file(fd)

    def sync_directory(fd: int) -> None:
        calls.append(("dir", leaf(fd)))
        real.sync_directory(fd)

    return replace(real, sync_file=sync_file, sync_directory=sync_directory), calls


def tampering(real: Filesystem, action: Callable[[int], None]) -> Filesystem:
    """Run ``action`` on each copy's descriptor just before its real sync."""

    def sync_file(fd: int) -> None:
        action(fd)
        real.sync_file(fd)

    return replace(real, sync_file=sync_file)
