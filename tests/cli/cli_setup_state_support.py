#!/usr/bin/env python3
# Imported by the state directory line tests; not run on its own.
"""Run the real setup check for one state directory and compare the tree."""

import json
import os
import stat
from contextlib import contextmanager
from typing import TYPE_CHECKING

from cli_setup_support import Account, run, settings

from compute_ops.cli.durable_ancestor import durable_ancestor
from compute_ops.core.state.filesystem import native_filesystem

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from click.testing import Result

ABSENT = (
    "no records found there; new ones can be created. If you have rented or "
    "adopted anything with this program before, check state_dir and that the disk "
    "is mounted. The last test of the filesystem runs only when records are created"
)
CONFIRM = (
    ". The first use will also ask you to declare that this storage's own "
    "directory entry survives a crash"
)
EXISTING = (
    "the state database opens and no recovery is pending; this check does not read "
    "individual records or compare their Vast account with your API key"
)


def absent_line(place: str, root: Path) -> str:
    """Return the passing line, with what this host's parents call for."""
    declared = durable_ancestor(root, native_filesystem()).requires_declaration
    suffix = CONFIRM if declared else ""
    return f"ok: state directory: {place}: {ABSENT}{suffix}"


def written(folder: Path, state_dir: str) -> Path:
    """Write usable settings which name ``state_dir``, and their key pair."""
    path = folder / "config.yml"
    path.write_text(json.dumps({**settings(folder), "state_dir": state_dir}))
    return path


def checked(path: Path) -> tuple[Result, str]:
    """Run setup-check; return the run and its third line, the state directory."""
    done = run(path, Account())
    return done, done.stdout.splitlines()[2]


def tree(top: Path) -> dict[str, tuple[int, bytes]]:
    """Return every entry below ``top`` with its mode and contents or link target.

    SQLite rewrites its shared index on any read, so only that file's name and
    mode are kept.
    """
    found = {}
    for path in sorted(top.rglob("*")):
        mode = path.lstat().st_mode
        content = b""
        if stat.S_ISLNK(mode):
            content = os.fsencode(path.readlink())
        elif stat.S_ISREG(mode) and not path.name.endswith("-shm"):
            content = path.read_bytes()
        found[str(path.relative_to(top))] = (mode, content)
    return found


@contextmanager
def unwritable(path: Path) -> Iterator[None]:
    """Require real denial of new entries in ``path``, then restore the owner."""
    path.chmod(0o500)
    try:
        assert not os.access(path, os.W_OK), (
            "Run storage checks as an unprivileged user"
        )
        yield
    finally:
        path.chmod(0o700)
