"""Verify the actual filesystem kind and mount identity of an owned directory."""

import os
from pathlib import Path

from storage_probe import inspect_storage
from xfs_parallel_worker import placement


def _descriptor(path: Path) -> tuple[int, int]:
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        info = Path(f"/proc/self/fdinfo/{fd}").read_text(encoding="ascii")
        device = os.fstat(fd).st_dev
    finally:
        os.close(fd)
    rows = [line.split() for line in info.splitlines() if line.startswith("mnt_id:")]
    if len(rows) != 1 or device != path.stat().st_dev:
        message = f"Cannot identify a coherent mount for {path}"
        raise ValueError(message)
    return int(rows[0][1]), device


def where(path: Path, kind: str) -> tuple[int, int]:
    """Return the mount and device of a directory of exactly the expected kind."""
    if kind == "xfs":
        return placement(path)
    found = inspect_storage(path).kind
    if found != kind:
        message = f"Expected {kind}; found {found} at {path}"
        raise ValueError(message)
    return _descriptor(path)
