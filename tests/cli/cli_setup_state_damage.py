#!/usr/bin/env python3
# Imported by the state directory refusal tests; not run on its own.
"""Damage real published state and name the line each damage must give."""

import shutil
from typing import TYPE_CHECKING
from uuid import uuid4

from damaged_page_support import tear_table
from host_key_state import recovering
from older_state_support import mark_older
from state_fixtures import bind

from compute_ops.core.state.installation_files import DATABASE
from compute_ops.core.state.schema import SCHEMA_VERSION

if TYPE_CHECKING:
    from pathlib import Path

OLDER = (
    f"Older state schema 2; this release supports {SCHEMA_VERSION} and cannot upgrade "
    "it. Check on the provider's website that nothing recorded in this state still "
    "exists or bills, then use a new state directory, or keep using the release that "
    "wrote this one"
)
RECOVERY = (
    "restoration recovery is active; `compute-ops restore-state --resume` reassesses it"
)


def unnameable(path: str) -> tuple[str, str]:
    """Name a path no file can have; the line shows the character escaped."""
    shown = path.replace("\0", "\\x00").replace("\ud800", "\\ud800")
    reason = "it holds a character which no path can have"
    return path, f"Cannot use state directory {shown}: {reason}"


def nul(top: Path) -> tuple[str, str]:
    return unnameable(f"{top}/a\0b")


def surrogate(top: Path) -> tuple[str, str]:
    return unnameable(f"{top}/a\ud800b")


def lost(top: Path) -> tuple[str, str]:
    root = bind(top).root
    shutil.rmtree(root / "active")
    reason = f"Missing active installation at {root}; check path or restore"
    return str(root), f"{root}: {reason}"


def interrupted(top: Path) -> tuple[str, str]:
    root = bind(top).root
    (root / f"stage-{uuid4().hex}").mkdir(mode=0o700)
    reason = f"Interrupted publication at {root}; inspect before proceeding"
    return str(root), f"{root}: {reason}"


def damaged(top: Path) -> tuple[str, str]:
    root = bind(top).root
    database = root / "active" / DATABASE
    for suffix in ("-wal", "-shm"):
        database.with_name(DATABASE + suffix).unlink(missing_ok=True)
    database.write_bytes(b"not a database " * 512)
    reason = f"Cannot configure {database}; check WAL access, locks and integrity"
    return str(root), f"{root}: {reason}"


def torn(top: Path) -> tuple[str, str]:
    root = bind(top).root
    tear_table(root / "active" / DATABASE, "restoration")
    reason = "Cannot inspect state; check locks, WAL access and integrity"
    return str(root), f"{root}: {reason}"


def older(top: Path) -> tuple[str, str]:
    root = bind(top).root
    mark_older(root / "active" / DATABASE)
    return str(root), f"{root}: {OLDER}"


def pending(top: Path) -> tuple[str, str]:
    bound = bind(top)
    recovering(bound.root, bound.account)
    return str(bound.root), f"{bound.root}: {RECOVERY}"
