#!/usr/bin/env python3
# Classify local test storage for the routine and persistent Make targets.
"""Recognize conservative filesystem candidates without writing probe files."""

import os
import plistlib
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from linux_storage import local_disk

_MIN_FREE: Final = 64 * 1024 * 1024
_LINUX_DISKS: Final = frozenset({"xfs", "ext4", "btrfs", "f2fs"})
_MAC_BUSES: Final = frozenset({"Apple Fabric", "PCI-Express", "SATA", "USB"})


@dataclass(frozen=True, slots=True)
class Storage:
    """Observed filesystem type and eligibility for persistent verification."""

    kind: str
    persistent: bool = False


def linux_mount(row: str, devices: Path) -> Storage:
    """Classify the matching mountinfo row without trusting its path as a command."""
    fields = row.partition(" - ")[2].split()
    if len(fields) < 3:
        return Storage("unknown")
    kind, number = fields[0], row.split(maxsplit=3)[2]
    disk = kind in _LINUX_DISKS and local_disk(devices, number)
    return Storage(kind, persistent=disk)


def _linux(path: Path) -> Storage:
    """Identify the actual mount, including bind mounts, by open directory ID."""
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        info = Path(f"/proc/self/fdinfo/{fd}").read_text(encoding="ascii")
    finally:
        os.close(fd)
    match = re.search(r"^mnt_id:\s*(\d+)$", info, re.MULTILINE)
    if not match:
        return Storage("unknown")
    prefix = match[1] + " "
    with Path("/proc/self/mountinfo").open(encoding="utf-8", errors="replace") as rows:
        row = next((row for row in rows if row.startswith(prefix)), "")
        return linux_mount(row, Path("/sys/dev/block"))


def mac_volume(data: bytes) -> Storage:
    """Reject disk images, unknown buses and unrecognized macOS filesystems."""
    info: object = plistlib.loads(data)
    if not isinstance(info, dict):
        return Storage("unknown")
    kind = info.get("FilesystemType")
    if not isinstance(kind, str) or kind not in {"apfs", "hfs"}:
        return Storage("unknown")
    bus = info.get("BusProtocol")
    return Storage(kind, persistent=isinstance(bus, str) and bus in _MAC_BUSES)


def _mac(path: Path) -> Storage:
    """Use the system disk utility on the enclosing mount, without a shell."""
    mount = path
    while not mount.is_mount() and mount != mount.parent:
        mount = mount.parent
    if mount.stat().st_dev != path.stat().st_dev:
        return Storage("unknown")
    result = subprocess.run(  # noqa: S603 -- fixed binary and absolute mount point
        ["/usr/sbin/diskutil", "info", "-plist", str(mount)],
        capture_output=True,
        timeout=5,
        check=True,
    )
    return mac_volume(result.stdout)


_PROBES: Final = {"linux": _linux, "darwin": _mac}


def inspect_storage(path: Path) -> Storage:
    """Require accessible space; missing mount metadata is never persistence proof."""
    if not path.is_dir() or not os.access(path, os.W_OK | os.X_OK):
        message = "Expected a writable, searchable test directory"
        raise OSError(message)
    space = os.statvfs(path)
    if space.f_bavail * space.f_frsize < _MIN_FREE:
        message = "Test storage needs at least 64 MiB free"
        raise OSError(message)
    probe = _PROBES.get(sys.platform)
    try:
        return probe(path) if probe is not None else Storage("unknown")
    except (OSError, subprocess.SubprocessError, plistlib.InvalidFileException):
        return Storage("unknown")
