#!/usr/bin/env python3
# Fingerprint managed state when checking that a report leaves it untouched.
"""Report tests may ignore SQLite coordination files, never storage changes."""

import stat
from hashlib import sha256
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


def _coordination(path: Path) -> bool:
    """Return whether SQLite alone may create or refresh this file for a reader."""
    if path.name.endswith("-shm"):
        return True
    return path.name.endswith("-wal") and path.stat().st_size == 0


def tree_state(root: Path) -> dict[str, str]:
    """Name every entry below a root with its permission bits and content digest.

    SQLite may recreate its shared-memory index, or an empty log, for any
    reader; those coordination files are the only things left out.
    """
    entries: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if _coordination(path):
            continue
        mode = f"{stat.S_IMODE(path.lstat().st_mode):04o}"
        digest = sha256(path.read_bytes()).hexdigest() if path.is_file() else "-"
        entries[str(path.relative_to(root))] = f"{mode} {digest}"
    return entries
