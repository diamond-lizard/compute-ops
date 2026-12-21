#!/usr/bin/env python3
# Stage admitted restores into disposable destinations with make pytest.
"""Real roots, backups and guards; the destination database is never opened."""

from typing import TYPE_CHECKING

from compute_ops.core.state.installation_files import DATABASE

if TYPE_CHECKING:
    from pathlib import Path


def database(root: Path) -> Path:
    """Name the outgoing database file without opening it."""
    return root / "active" / DATABASE


def remove_database(root: Path) -> None:
    """Make the outgoing database missing."""
    database(root).unlink()


def lock_database(root: Path) -> None:
    """Make the outgoing database unreadable by mode."""
    database(root).chmod(0)


def corrupt_database(root: Path) -> None:
    """Make the outgoing database bytes unreadable as SQLite."""
    database(root).write_bytes(b"not a database")


def facts(root: Path) -> list[tuple[str, int, int]]:
    """Name, inode and mtime of every active entry, from lstat only."""
    items = sorted((root / "active").iterdir())
    return [(p.name, p.lstat().st_ino, p.lstat().st_mtime_ns) for p in items]


def sidecar(root: Path, suffix: str) -> Path:
    """Create a private SQLite sidecar file beside the outgoing database."""
    path = root / "active" / (DATABASE + suffix)
    path.touch(mode=0o600)
    return path
