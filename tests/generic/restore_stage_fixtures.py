#!/usr/bin/env python3
# Build consistent backups and snapshot an installed destination for staging tests.
"""Real settled rentals, real backups and a real outgoing installation."""

import shutil
import sqlite3
from contextlib import ExitStack, closing
from typing import TYPE_CHECKING

from backup_pins_assess_support import GOOD, ONE
from backup_pins_support import put, settled
from pin_support import fingerprints
from restore_verify_support import Fixture

from compute_ops.core.state.backup import backup_state
from compute_ops.core.state.installation_files import DATABASE
from compute_ops.core.state.layout import inspect_layout
from compute_ops.core.state.layout_entries import MARKER, RECEIPT
from compute_ops.core.state.managed_paths import directory_identity
from compute_ops.core.state.publication_context import Destination
from compute_ops.core.state.publication_receipt import Stable
from compute_ops.core.state.publication_tree import pin
from compute_ops.core.state.schema import TABLES

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.publication_io import Publication
    from compute_ops.core.state.transactions import Stamp


def consistent(
    tmp_path: Path, *, additional: tuple[str, bytes] | None = None
) -> Fixture:
    """Back up a settled rental whose recorded key matches its pin file exactly."""
    root = tmp_path / "source"
    settled(root)
    put(root, ONE, GOOD)
    if additional is not None:
        put(root, *additional)
    result = backup_state(root, fingerprints)
    scratch = tmp_path / "scratch"
    scratch.mkdir(mode=0o700)
    if additional is None:
        assert result.manifest.discrepancies == []
    return Fixture(result.path, scratch, result.manifest, ONE)


def outgoing(job: Publication, expected: Stamp) -> Destination:
    """Describe the installed destination exactly as a restore coordinator would."""
    layout = inspect_layout(job.guard)
    assert isinstance(layout.receipt, Stable)
    with ExitStack() as stack:
        inode = directory_identity(pin(stack, job, "active").fd)
    return Destination(layout.receipt, expected, inode)


def active_state(root: Path, copy: Path) -> tuple[object, ...]:
    """Capture what staging must not change: names, bytes, receipt and records.

    A pending stage makes the library refuse normal access to the active tree,
    so the tree is copied to ``copy`` and its records are read from the copy.
    """
    active = root / "active"
    shutil.copytree(active, copy)
    names = sorted(p.name for p in active.iterdir())
    files = {p.name: p.read_bytes() for p in (active / "known-hosts").iterdir()}
    with closing(sqlite3.connect(copy / DATABASE)) as db:
        rows = [db.execute(f"SELECT * FROM {t}").fetchall() for t in TABLES]  # noqa: S608
    receipt = (root / RECEIPT).read_bytes()
    return names, (active / MARKER).read_bytes(), files, receipt, rows
